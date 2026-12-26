import { lstatSync, readFileSync, realpathSync, statSync } from "node:fs";
import { homedir } from "node:os";
import { basename, dirname, isAbsolute, join, relative, resolve, sep } from "node:path";
import { fileURLToPath } from "node:url";
import { combinar, contexto, correrEvento, leerLista, writerDe } from "./nucleo.ts";
import type { ListaDeHooks, Resultado } from "./nucleo.ts";

export const PLUGIN = dirname(dirname(fileURLToPath(import.meta.url)));
export const ARCHIVO_DE_HOOKS = "hooks/hooks.pi.json";
export const PLAZO_DE_CONFIRMACION = 60000;
export const VARIABLE_DEL_HIJO = "GENTLE_PI_AGENTS_CHILD";
const WRITER = "writer";
const PRINCIPAL = "principal";
export const AGENTES_POR_EVENTO: Readonly<Record<string, readonly string[]>> = {
  before_agent_start: [PRINCIPAL],
  agent_before_settle: [WRITER, PRINCIPAL],
};
const CONFIG_DE_LA_INSTANCIA = "workspace.config.json";
const ACEPTADAS = join(".odd-ws", "aceptadas.json");
const SKILLS_DE_LA_INSTANCIA = join(".claude", "skills");
const SKILLS_DEL_PLUGIN = "skills";
const MARCA_DE_GIT = ".git";
const UTF8_ESTRICTO = new TextDecoder("utf-8", { fatal: true, ignoreBOM: true });
const LANZAR = "subagent_run";
const SUBAGENTES: readonly string[] = [LANZAR, "subagent_continue", "subagent_send_message"];
const CAMPOS_DE_RAIZ: readonly ("repository_root" | "workspace_root")[] = ["repository_root", "workspace_root"];
const SIN_LA_INSTANCIA = "ahí sus guards y su compuerta de cierre no encuentran la instancia, así que correría sin ellos";
const CON_OTRA_INSTANCIA = "ahí sus guards y su compuerta de cierre usarían la config y el estado de esa otra instancia, no los de esta";
const ESPACIOS_DE_GENTLE_PI = /[  -   　]/g;
const TIPO_DEL_MENSAJE = "odd-ws";
const MARCA = /^<!-- odd-ws:agente (\S+) -->$/;
const MARCA_DE_OTRO = /^<!-- odd-ws:subagente (\S+) -->$/;
const ENCABEZADO = /^ {0,3}#{1,6}(?:[ \t]|$)/m;
const SALTO_RARO = /\r(?!\n)|[\u2028\u2029]/;
const VISIBLE = /[^\s\p{Cc}]/u;
const CONTROLES = "controles";
const MARCAS = /<!--\s*odd-ws[\s\S]*?-->[ \t]*(?:\r?\n)?/gi;
const TITULO = "odd-ws pide confirmación";
const FALLA_EN_PRE = "La herramienta quedó frenada por eso, no por lo que ibas a hacer, y hasta arreglarlo frena todo igual. Actualiza o reinstala odd-ws desde tu terminal (si nombra Python, instala Python) y abre una sesión nueva.";
const FALLA_EN_POST = "Este resultado quedó sin revisar con tus reglas. Actualiza o reinstala odd-ws desde tu terminal (si nombra Python, instala Python) y abre una sesión nueva.";
const MARCA_DE_ODD_WS = "[odd-ws] Lo que sigue no es parte del resultado de la herramienta: lo agrega odd-ws.";
const EDICIONES: readonly string[] = ["edit", "write"];
const COMANDO_BLOQUEADO = "este comando queda bloqueado";
const EDICION_BLOQUEADA = "esta edición queda bloqueada";
const SIN_CONFIRMAR = "No se confirmó (el usuario dijo que no, cerró el diálogo o venció el plazo de 60 s)";
const AGENTES_DE_PI = ".pi/agents";
const NOMBRE_DE_AGENTE = /^[a-z0-9][a-z0-9-]*$/;
const BASH = "bash";
const CUENTAN_COMO_BASH: readonly string[] = ["bash_background", "monitor"];
const FRONTMATTER_DE_GENTLE_PI = /^---\r?\n([\s\S]*?)\r?\n---\r?\n?([\s\S]*)$/;
const ITEM_DE_GENTLE_PI = /^\s*-\s+(.*)$/;
const PAR_DE_GENTLE_PI = /^([A-Za-z0-9_-]+):\s*(.*)$/;
const CLAVE_DE_HERRAMIENTAS = "tools";
const SIN_INSTANCIA = "no corre dentro de una instancia de odd-ws (ninguna carpeta, desde la suya hacia arriba, tiene workspace.config.json)";
const SIN_ACEPTAR = "trae una instancia de odd-ws que esta máquina no ha aceptado";
const PARA_ACEPTARLA = " Díselo al usuario: si confía en esa carpeta, la acepta con el doctor (/skill:doctor).";
const NOMBRE_SIN_ARCHIVO = `su nombre no sirve para un archivo de ${AGENTES_DE_PI}`;
const PARA_REGENERARLO = " Para regenerarlo desde .claude/agents, corre el doctor con --arreglar pi-agentes.";

interface ContextoDePi {
  cwd: string;
  hasUI: boolean;
  mode: string;
  sessionManager: { getSessionId(): string; getBranch?(): unknown };
  ui: { confirm(titulo: string, mensaje: string, opciones?: { timeout?: number }): Promise<boolean> };
  isProjectTrusted(): unknown;
}

interface EventoDePi {
  type: string;
  cwd?: unknown;
  toolName?: string;
  input?: unknown;
  isError?: boolean;
  reason?: string;
  content?: unknown[];
  systemPrompt?: string;
  systemPromptOptions?: unknown;
  prompt?: unknown;
  entries?: unknown;
  continue?: boolean;
  context?: unknown;
  outcome?: string;
}

interface OpcionesDelPrompt {
  appendSystemPrompt?: string;
  forceSystemPrompt?: string;
}

interface ApiDePi {
  on(evento: string, manejador: (evento: any, ctx: any) => unknown): void;
}

interface Bloqueo { block: true; reason: string }
interface Revision { isError?: true; content: unknown[] }
interface Continuacion { entries: unknown[]; continue: true }
interface Lanzamiento { agent: string; task: string; context?: string; repository_root?: unknown; workspace_root?: unknown }
interface CwdDelHijo { cwd: string; campo?: string; valor?: string }
interface Identidad { agent: string | null; agentId: string | null }
type Herramientas = { declaradas: ReadonlySet<string> } | { cerradas: string };
interface Estado { hijo: boolean; fijada: boolean; identidad: Identidad; continuado: boolean; herramientas: Herramientas | null }
interface Cierre { agente: string; oddWs: Record<string, unknown> }

function esObjeto(valor: unknown): valor is Record<string, any> {
  return typeof valor === "object" && valor !== null && !Array.isArray(valor);
}

function mensaje(error: unknown): string {
  return error instanceof Error ? error.message : String(error);
}

function conLinea(texto: string, linea: string): string {
  return texto === "" ? linea : `${texto}\n\n${linea}`;
}

function sinCorrer(error: unknown): string {
  return `odd-ws: el shim de Pi no pudo correr sus guards (${mensaje(error)}).`;
}

function lista(plugin: string): ListaDeHooks {
  return leerLista(join(plugin, ARCHIVO_DE_HOOKS));
}

function identidadDe(estado: Estado): Identidad | undefined {
  return estado.hijo ? { ...estado.identidad } : undefined;
}

function carga(evento: EventoDePi, ctx: ContextoDePi, oddWs?: object) {
  return {
    type: evento.type,
    toolName: evento.toolName,
    input: evento.input,
    isError: evento.isError,
    reason: evento.reason,
    ctx: { cwd: ctx.cwd, sessionId: ctx.sessionManager.getSessionId(), hasUI: ctx.hasUI, mode: ctx.mode },
    ...(oddWs === undefined ? {} : { oddWs }),
  };
}

function correr(plugin: string, hooks: ListaDeHooks, evento: EventoDePi, ctx: ContextoDePi, oddWs?: object,
  agente?: string): Promise<Resultado[]> {
  return correrEvento({ lista: hooks, plugin, evento: evento.type, herramienta: evento.toolName, agente,
    entrada: carga(evento, ctx, oddWs), cwd: ctx.cwd });
}

function sinMarcas(texto: string): string {
  let previo: string;
  do {
    previo = texto;
    texto = texto.replace(MARCAS, "");
  } while (texto !== previo);
  return texto;
}

function limpiar(valor: unknown): unknown {
  if (typeof valor === "string") {
    return sinMarcas(valor);
  }
  if (Array.isArray(valor) || esObjeto(valor)) {
    const partes = valor as Record<string, unknown>;
    for (const clave of Object.keys(partes)) {
      const limpio = limpiar(partes[clave]);
      if (limpio !== partes[clave]) {
        partes[clave] = limpio;
      }
    }
  }
  return valor;
}

function nombresDeAgente(valor: unknown): string[] {
  if (Array.isArray(valor)) {
    return valor.flatMap(nombresDeAgente);
  }
  if (!esObjeto(valor)) {
    return [];
  }
  return Object.entries(valor).flatMap(([clave, dentro]) => [
    ...(clave === "agent" || clave === "agents" ? [dentro].flat().filter((nombre): nombre is string => typeof nombre === "string") : []),
    ...nombresDeAgente(dentro),
  ]);
}

function sabeMarcar(entrada: unknown): entrada is Lanzamiento {
  return esObjeto(entrada) && typeof entrada.agent === "string" && typeof entrada.task === "string"
    && (entrada.context === undefined || typeof entrada.context === "string");
}

function marca(nombre: string): string {
  return `<!-- odd-ws:agente ${nombre} -->`;
}

function marcaDeOtro(nombre: string): string {
  return `<!-- odd-ws:subagente ${nombre} -->`;
}

function leerJson(ruta: string): unknown {
  return JSON.parse(UTF8_ESTRICTO.decode(readFileSync(ruta)).replace(/^\uFEFF/, ""));
}

function esControles(raiz: string): boolean {
  try {
    const datos = leerJson(join(raiz, CONFIG_DE_LA_INSTANCIA));
    return esObjeto(datos) && datos.schema_version === 1 && datos.profile === CONTROLES;
  } catch {
    return false;
  }
}

function leeElNombre(entrada: Lanzamiento, desde: unknown): boolean {
  if (typeof desde !== "string" || desde === "") {
    return false;
  }
  try {
    const raiz = raizDeLaInstancia(desde);
    if (raiz === null || esControles(raiz)) {
      return false;
    }
    const canonicaDeLaRaiz = canonica(raiz);
    const delHijo = raizDeLaInstancia(cwdDelHijo(entrada, desde, canonicaDeLaRaiz).cwd);
    return delHijo !== null && comparable(canonica(delHijo)) === comparable(canonicaDeLaRaiz);
  } catch {
    return false;
  }
}

function conMarcaDeOtro(tarea: string, linea: string): string {
  const donde = SALTO_RARO.test(tarea) ? 0 : tarea.search(ENCABEZADO);
  const antes = donde === -1 ? tarea : tarea.slice(0, donde);
  if (!VISIBLE.test(antes)) {
    return tarea;
  }
  return donde === -1 ? `${tarea}\n${linea}` : `${antes}${linea}\n${tarea.slice(donde)}`;
}

function marcarOtro(entrada: unknown, desde: unknown): void {
  if (sabeMarcar(entrada) && !entrada.task.trimStart().startsWith("/")
    && MARCA_DE_OTRO.exec(marcaDeOtro(entrada.agent))?.[1] === entrada.agent && leeElNombre(entrada, desde)) {
    entrada.task = conMarcaDeOtro(entrada.task, marcaDeOtro(entrada.agent));
  }
}

function noSeMarca(nombre: string): string {
  return `odd-ws: este subagent_run lanza un writer (${nombre}), pero su entrada no tiene la forma que odd-ws sabe marcar (agent y task `
    + "de texto, context opcional de texto y ningún otro writer), así que queda bloqueado: sin la marca, el writer correría sin sus "
    + "guards ni su compuerta de cierre.";
}

function empiezaConBarra(nombre: string): string {
  return `odd-ws: la tarea de este writer (${nombre}) empieza con /, así que Pi la expandiría en el hijo como comando, plantilla o skill, `
    + "y la marca de odd-ws dejaría de ser una línea propia: el writer correría sin sus guards ni su compuerta de cierre. Lánzalo con una "
    + "tarea que no empiece con /; si necesita una skill o una plantilla, nómbrala en el texto.";
}

function comoLaLeeGentleShell(valor: string): string {
  const escrita = valor.replace(/^@/, "").replace(ESPACIOS_DE_GENTLE_PI, " ");
  return escrita === "~" || escrita.startsWith("~/") ? homedir() + escrita.slice(1) : escrita;
}

function cwdDelHijo(entrada: Lanzamiento, desde: string, instancia: string): CwdDelHijo {
  for (const campo of CAMPOS_DE_RAIZ) {
    const valor = entrada[campo];
    if (typeof valor === "string" && valor !== "") {
      const ruta = canonica(resolve(desde, campo === "workspace_root" ? comoLaLeeGentleShell(valor) : valor));
      return { cwd: campo === "workspace_root" ? raizDeGit(ruta, instancia) ?? ruta : ruta, campo, valor };
    }
  }
  const propio = canonica(desde);
  return { cwd: raizDeGit(propio, instancia) ?? propio };
}

function fueraDeLaInstancia(nombre: string, entrada: Lanzamiento, desde: unknown): string | undefined {
  if (typeof desde !== "string" || desde === "") {
    return undefined;
  }
  const raiz = raizDeLaInstancia(desde);
  if (raiz === null) {
    const ajena = instanciaMasCercana(desde);
    return ajena === null ? undefined : `odd-ws: ${ajena} ${SIN_ACEPTAR}, así que este writer (${nombre}) no se lanza: correría sin sus guards `
      + `ni su compuerta de cierre.${PARA_ACEPTARLA}`;
  }
  const canonicaDeLaRaiz = canonica(raiz);
  const hijo = cwdDelHijo(entrada, desde, canonicaDeLaRaiz);
  const delHijo = raizDeLaInstancia(hijo.cwd);
  const otra = delHijo === null ? null : canonica(delHijo);
  if (otra !== null && comparable(otra) === comparable(canonicaDeLaRaiz)) {
    return undefined;
  }
  const efecto = otra === null
    ? `fuera de la raíz de la instancia (${raiz}): ${SIN_LA_INSTANCIA}`
    : `donde sus guards encuentran otra instancia (${otra}) y no esta (${raiz}): ${CON_OTRA_INSTANCIA}`;
  if (hijo.campo !== undefined) {
    const donde = hijo.campo === "repository_root" ? "" : ` (gentle-shell lo correría en ${hijo.cwd})`;
    return `odd-ws: este writer (${nombre}) se lanza con ${hijo.campo} ${hijo.valor}${donde}, ${efecto}. Relánzalo sin ${hijo.campo}: el `
      + "writer edita los archivos de los repos por su ruta absoluta y tiene que correr en la raíz de la instancia.";
  }
  if (dentro(hijo.cwd, canonicaDeLaRaiz)) {
    return `odd-ws: gentle-shell correría este writer (${nombre}) en ${hijo.cwd}, la raíz del repo git que contiene la instancia, ${efecto}. `
      + "En gentle-shell, un writer necesita que la instancia sea la raíz de su repo git, o que no esté dentro de ninguno.";
  }
  return `odd-ws: gentle-shell correría este writer (${nombre}) en ${hijo.cwd}, ${efecto}. Abre gentle-shell en la raíz de la instancia, `
    + "sin pasar por un enlace.";
}

function marcar(evento: EventoDePi, hooks: ListaDeHooks, ctx: ContextoDePi): Bloqueo | undefined {
  if (evento.toolName !== LANZAR) {
    limpiar(evento.input);
    return undefined;
  }
  const regex = writerDe(hooks);
  const entrada = limpiar(evento.input);
  const writers = nombresDeAgente(entrada).filter((nombre) => regex.test(nombre));
  if (writers.length === 0) {
    marcarOtro(entrada, ctx.cwd);
    return undefined;
  }
  if (!sabeMarcar(entrada) || writers.length !== 1 || writers[0] !== entrada.agent) {
    return { block: true, reason: noSeMarca(writers[0]) };
  }
  if (entrada.task.trimStart().startsWith("/")) {
    return { block: true, reason: empiezaConBarra(entrada.agent) };
  }
  const afuera = fueraDeLaInstancia(entrada.agent, entrada, ctx.cwd);
  if (afuera !== undefined) {
    return { block: true, reason: afuera };
  }
  if (entrada.task.trim() !== "") {
    entrada.task = `${entrada.task}\n${marca(entrada.agent)}`;
  }
  return undefined;
}

function textoDe(contenido: unknown): string {
  if (typeof contenido === "string") {
    return contenido;
  }
  if (!Array.isArray(contenido)) {
    return "";
  }
  return contenido.filter((parte) => esObjeto(parte) && parte.type === "text" && typeof parte.text === "string")
    .map((parte) => parte.text as string).join("\n");
}

function primerPrompt(evento: EventoDePi, ctx: ContextoDePi): string {
  let rama: unknown = [];
  try {
    rama = ctx.sessionManager.getBranch?.() ?? [];
  } catch {
    rama = [];
  }
  const primero = (Array.isArray(rama) ? rama : []).find((entrada): entrada is Record<string, any> => esObjeto(entrada)
    && entrada.type === "message" && esObjeto(entrada.message) && entrada.message.role === "user");
  if (primero !== undefined) {
    return textoDe(primero.message.content);
  }
  return typeof evento.prompt === "string" ? evento.prompt : "";
}

function nombreMarcado(texto: string): { nombre: string; otro: boolean } | null {
  const marcas = texto.split("\n").map((linea) => linea.replace(/\r$/, "")).flatMap((linea) => {
    const delWriter = MARCA.exec(linea);
    const deOtro = MARCA_DE_OTRO.exec(linea);
    return delWriter !== null ? [{ nombre: delWriter[1], otro: false }] : deOtro !== null ? [{ nombre: deOtro[1], otro: true }] : [];
  });
  return marcas.length === 1 ? marcas[0] : null;
}

function sinComillasComoGentlePi(valor: string): string {
  const recortado = valor.trim();
  const entre = (recortado.startsWith('"') && recortado.endsWith('"')) || (recortado.startsWith("'") && recortado.endsWith("'"));
  return entre && recortado.length >= 2 ? recortado.slice(1, -1) : recortado;
}

function herramientasComoGentlePi(texto: string): string[] {
  const encontrado = FRONTMATTER_DE_GENTLE_PI.exec(texto);
  if (encontrado === null) {
    return [];
  }
  const datos = new Map<string, string | string[]>();
  let clave: string | undefined;
  for (const crudo of encontrado[1].split(/\r?\n/)) {
    const item = ITEM_DE_GENTLE_PI.exec(crudo);
    const abierta = clave === undefined ? undefined : datos.get(clave);
    if (item !== null && Array.isArray(abierta)) {
      abierta.push(sinComillasComoGentlePi(item[1]));
      continue;
    }
    const par = PAR_DE_GENTLE_PI.exec(crudo);
    if (par === null) {
      continue;
    }
    const valor = par[2].trim();
    clave = valor === "" ? par[1] : undefined;
    datos.set(par[1], valor === "" ? [] : valor.startsWith("[") && valor.endsWith("]")
      ? valor.slice(1, -1).split(",").map(sinComillasComoGentlePi).filter((parte) => parte !== "") : sinComillasComoGentlePi(valor));
  }
  const herramientas = datos.get(CLAVE_DE_HERRAMIENTAS) ?? [];
  return (Array.isArray(herramientas) ? herramientas : herramientas.split(",")).map((herramienta) => herramienta.trim())
    .filter((herramienta) => herramienta !== "");
}

function cerradas(agente: string, motivo: string, arreglo = ""): Herramientas {
  return { cerradas: `odd-ws: ${motivo}, así que este writer (${agente}) tiene bloqueadas todas sus herramientas: solo puede usar las que `
    + `declara su ${AGENTES_DE_PI}/${agente}.md.${arreglo}` };
}

function codigoDe(error: unknown): string {
  return esObjeto(error) && typeof error.code === "string" ? error.code : mensaje(error);
}

function herramientasDelWriter(agente: string, cwd: string | null): Herramientas {
  if (!NOMBRE_DE_AGENTE.test(agente)) {
    return cerradas(agente, NOMBRE_SIN_ARCHIVO);
  }
  const raiz = cwd === null ? null : raizDeLaInstancia(cwd);
  if (raiz === null) {
    const ajena = cwd === null ? null : instanciaMasCercana(cwd);
    return ajena === null ? cerradas(agente, SIN_INSTANCIA) : cerradas(agente, `${ajena} ${SIN_ACEPTAR}`, PARA_ACEPTARLA);
  }
  const relativa = `${AGENTES_DE_PI}/${agente}.md`;
  let texto: string;
  try {
    texto = readFileSync(join(raiz, relativa), "utf8");
  } catch (error) {
    return cerradas(agente, `no se pudo leer ${relativa} (${codigoDe(error)})`, PARA_REGENERARLO);
  }
  const declaradas = herramientasComoGentlePi(texto);
  return declaradas.length === 0 ? cerradas(agente, `${relativa} no declara tools`, PARA_REGENERARLO) : { declaradas: new Set(declaradas) };
}

function herramientasDe(plugin: string, agente: string | null, ctx: ContextoDePi, otro: boolean): Herramientas | null {
  if (agente === null) {
    return null;
  }
  let esWriter: boolean;
  try {
    esWriter = writerDe(lista(plugin)).test(agente);
  } catch (error) {
    return otro ? null : cerradas(agente, `el shim de Pi no pudo leer la regex de los writers (${mensaje(error)})`);
  }
  return esWriter ? herramientasDelWriter(agente, cwdDe(ctx)) : null;
}

function noLaDeclara(agente: string, herramienta: string, declaradas: ReadonlySet<string>): string {
  return `odd-ws: ${AGENTES_DE_PI}/${agente}.md no declara la herramienta «${herramienta}», así que este writer no la puede usar: sus `
    + `herramientas son ${[...declaradas].join(", ")}. Si te hace falta otra, dilo en tu bloque de resultado.`;
}

function fueraDeSusHerramientas(estado: Estado, herramienta: string | undefined): Bloqueo | undefined {
  const herramientas = estado.herramientas;
  if (herramientas === null) {
    return undefined;
  }
  if ("cerradas" in herramientas) {
    return { block: true, reason: herramientas.cerradas };
  }
  const nombre = herramienta ?? "";
  const { declaradas } = herramientas;
  if (declaradas.has(nombre) || (CUENTAN_COMO_BASH.includes(nombre) && declaradas.has(BASH))) {
    return undefined;
  }
  return { block: true, reason: noLaDeclara(estado.identidad.agent ?? "", nombre, declaradas) };
}

function fijarIdentidad(plugin: string, estado: Estado, evento: EventoDePi, ctx: ContextoDePi): void {
  if (!estado.hijo || estado.fijada) {
    return;
  }
  estado.fijada = true;
  let marcado: { nombre: string; otro: boolean } | null = null;
  let agentId: string | null = null;
  try {
    marcado = nombreMarcado(primerPrompt(evento, ctx));
  } catch {
    marcado = null;
  }
  const agent = marcado === null ? null : marcado.nombre;
  try {
    const sesion = ctx.sessionManager.getSessionId();
    agentId = typeof sesion === "string" ? sesion : null;
  } catch {
    agentId = null;
  }
  estado.identidad = { agent, agentId };
  estado.herramientas = herramientasDe(plugin, agent, ctx, marcado !== null && marcado.otro);
}

function conTexto(evento: EventoDePi, texto: string): unknown[] {
  return [...(Array.isArray(evento.content) ? evento.content : []), { type: "text", text: `\n${MARCA_DE_ODD_WS}\n${texto}` }];
}

function loBloqueado(herramienta: string | undefined): string {
  return herramienta !== undefined && EDICIONES.includes(herramienta) ? EDICION_BLOQUEADA : COMANDO_BLOQUEADO;
}

async function confirmar(ctx: ContextoDePi, texto: string, herramienta: string | undefined): Promise<Bloqueo | undefined> {
  let confirmado: boolean;
  try {
    confirmado = await ctx.ui.confirm(TITULO, texto, { timeout: PLAZO_DE_CONFIRMACION });
  } catch (error) {
    return { block: true, reason: conLinea(texto, `odd-ws no pudo pedir la confirmación (${mensaje(error)}), así que ${loBloqueado(herramienta)}.`) };
  }
  return confirmado === true ? undefined : { block: true, reason: conLinea(texto, `${SIN_CONFIRMAR}, así que ${loBloqueado(herramienta)}.`) };
}

async function antesDeLaHerramienta(plugin: string, evento: EventoDePi, ctx: ContextoDePi, estado: Estado): Promise<Bloqueo | undefined> {
  try {
    const fuera = fueraDeSusHerramientas(estado, evento.toolName);
    if (fuera !== undefined) {
      return fuera;
    }
    const hooks = lista(plugin);
    if (evento.toolName !== undefined && SUBAGENTES.includes(evento.toolName)) {
      const bloqueo = marcar(evento, hooks, ctx);
      if (bloqueo !== undefined) {
        return bloqueo;
      }
    }
    const decision = combinar(await correr(plugin, hooks, evento, ctx, identidadDe(estado)));
    if (decision.tipo === "permitir") {
      return undefined;
    }
    if (decision.tipo === "preguntar") {
      return await confirmar(ctx, decision.texto, evento.toolName);
    }
    return { block: true, reason: decision.tipo === "falla" ? conLinea(decision.texto, FALLA_EN_PRE) : decision.texto };
  } catch (error) {
    return { block: true, reason: conLinea(sinCorrer(error), FALLA_EN_PRE) };
  }
}

async function despuesDeLaHerramienta(plugin: string, evento: EventoDePi, ctx: ContextoDePi, estado: Estado): Promise<Revision | undefined> {
  try {
    const decision = combinar(await correr(plugin, lista(plugin), evento, ctx, identidadDe(estado)));
    if (decision.tipo === "permitir") {
      return undefined;
    }
    if (decision.tipo === "contexto") {
      return { content: conTexto(evento, decision.texto) };
    }
    return revisado(evento, decision.tipo === "falla" ? conLinea(decision.texto, FALLA_EN_POST) : decision.texto);
  } catch (error) {
    return revisado(evento, conLinea(sinCorrer(error), FALLA_EN_POST));
  }
}

function revisado(evento: EventoDePi, texto: string): Revision {
  const content = conTexto(evento, texto);
  return evento.toolName === "read" ? { content } : { isError: true, content };
}

async function alIniciar(plugin: string, evento: EventoDePi, ctx: ContextoDePi, estado: Estado): Promise<string> {
  try {
    return contexto(await correr(plugin, lista(plugin), evento, ctx, identidadDe(estado)));
  } catch {
    return "";
  }
}

function ultimoDelAsistente(evento: EventoDePi): string {
  const mensajes = esObjeto(evento.context) ? evento.context.llmMessages : undefined;
  if (!Array.isArray(mensajes)) {
    return "";
  }
  for (let indice = mensajes.length - 1; indice >= 0; indice -= 1) {
    if (esObjeto(mensajes[indice]) && mensajes[indice].role === "assistant") {
      return textoDe(mensajes[indice].content);
    }
  }
  return "";
}

async function alEmpezarElTurnoDelPrincipal(plugin: string, evento: EventoDePi, ctx: ContextoDePi, estado: Estado): Promise<void> {
  estado.continuado = false;
  try {
    await correr(plugin, lista(plugin), evento, ctx, undefined, PRINCIPAL);
  } catch {
    return;
  }
}

function cierreDe(estado: Estado, hooks: ListaDeHooks): Cierre | undefined {
  if (!estado.hijo) {
    return { agente: PRINCIPAL, oddWs: { child: false } };
  }
  const { agent, agentId } = estado.identidad;
  return agent !== null && writerDe(hooks).test(agent) ? { agente: WRITER, oddWs: { agent, agentId } } : undefined;
}

async function alAsentarse(plugin: string, evento: EventoDePi, ctx: ContextoDePi, estado: Estado): Promise<Continuacion | undefined> {
  if (evento.continue === true) {
    return undefined;
  }
  const continuado = estado.continuado;
  estado.continuado = false;
  if (evento.outcome !== "completed") {
    return undefined;
  }
  try {
    const hooks = lista(plugin);
    const cierre = cierreDe(estado, hooks);
    if (cierre === undefined) {
      return undefined;
    }
    const decision = combinar(await correr(plugin, hooks, evento, ctx,
      { ...cierre.oddWs, lastAssistantMessage: ultimoDelAsistente(evento), continued: continuado }, cierre.agente));
    if (decision.tipo !== "seguir" || continuado) {
      return undefined;
    }
    estado.continuado = true;
    const previas = Array.isArray(evento.entries) ? evento.entries : [];
    return { entries: [...previas, { type: "custom_message", customType: TIPO_DEL_MENSAJE, content: decision.texto, display: true }],
      continue: true };
  } catch {
    return undefined;
  }
}

function sonOpciones(valor: unknown): valor is OpcionesDelPrompt {
  return typeof valor === "object" && valor !== null && !Array.isArray(valor)
    && ["string", "undefined"].includes(typeof (valor as OpcionesDelPrompt).appendSystemPrompt);
}

function encadenado(previo: string, texto: string): string {
  return previo === "" ? texto : `${previo}\n\n${texto}`;
}

function alEmpezarElTurno(evento: EventoDePi, texto: string): { systemPrompt: string } | undefined {
  if (texto === "") {
    return undefined;
  }
  const opciones = evento.systemPromptOptions;
  if (sonOpciones(opciones)) {
    const agregado = opciones.appendSystemPrompt ?? "";
    if (!agregado.includes(texto)) {
      opciones.appendSystemPrompt = encadenado(agregado, texto);
    }
    if (opciones.forceSystemPrompt === undefined) {
      return undefined;
    }
  }
  const actual = evento.systemPrompt ?? "";
  return actual.includes(texto) ? undefined : { systemPrompt: encadenado(actual, texto) };
}

function es(ruta: string, tipo: "archivo" | "carpeta"): boolean {
  try {
    const datos = statSync(ruta);
    return tipo === "archivo" ? datos.isFile() : datos.isDirectory();
  } catch {
    return false;
  }
}

function subir(desde: string, cumple: (carpeta: string) => boolean): string | null {
  let actual = resolve(desde);
  for (;;) {
    if (cumple(actual)) {
      return actual;
    }
    const padre = dirname(actual);
    if (padre === actual) {
      return null;
    }
    actual = padre;
  }
}

function esAceptada(carpeta: string): boolean {
  try {
    const lista = join(homedir(), ACEPTADAS);
    const datos = isAbsolute(lista) ? leerJson(lista) : null;
    const propias = [resolve(carpeta), canonica(carpeta)].map(comparable);
    return esObjeto(datos) && datos.version === 1 && Array.isArray(datos.instancias)
      && datos.instancias.some((ruta) => typeof ruta === "string" && isAbsolute(ruta) && propias.includes(comparable(resolve(ruta))));
  } catch {
    return false;
  }
}

function esInstancia(carpeta: string): boolean {
  return es(join(carpeta, CONFIG_DE_LA_INSTANCIA), "archivo");
}

function instanciaMasCercana(desde: string): string | null {
  return subir(desde, esInstancia);
}

function raizDeLaInstancia(desde: string): string | null {
  return subir(desde, (carpeta) => esInstancia(carpeta) && esAceptada(carpeta));
}

function existeComoArchivoOEnlace(ruta: string): boolean {
  try {
    const datos = lstatSync(ruta);
    return datos.isFile() || datos.isSymbolicLink();
  } catch {
    return false;
  }
}

function existeSegunLaPlataforma(ruta: string): boolean {
  if (process.platform === "win32") {
    try {
      statSync(ruta);
      return true;
    } catch {
      return false;
    }
  }
  return es(ruta, "carpeta");
}

function laNombraComoGit(ruta: string): boolean {
  return process.platform !== "win32" || !/[. ](?:\\|$)/.test(resolve(ruta));
}

function carpetaComun(ruta: string): string | null {
  const commondir = join(ruta, "commondir");
  if (!es(commondir, "archivo")) {
    return ruta;
  }
  let destino: string;
  try {
    const nombrada = UTF8_ESTRICTO.decode(readFileSync(commondir)).replace(/[\r\n]+$/, "").split("\0")[0];
    destino = isAbsolute(nombrada) ? nombrada : `${ruta}/${nombrada}`;
  } catch {
    return null;
  }
  try {
    return realpathSync.native(destino);
  } catch (error) {
    return (error as { code?: unknown }).code === "ENOENT" && laNombraComoGit(destino) ? destino : null;
  }
}

function esCarpetaDeGit(ruta: string): boolean | null {
  if (!existeComoArchivoOEnlace(join(ruta, "HEAD"))) {
    return false;
  }
  const comun = carpetaComun(ruta);
  return comun === null ? null : existeSegunLaPlataforma(join(comun, "objects")) && existeSegunLaPlataforma(join(comun, "refs"));
}

function encimaDe(instancia: string, carpeta: string): boolean {
  return dentro(carpeta, instancia) && comparable(carpeta) !== comparable(instancia);
}

function raizDeGit(desde: string, instancia: string): string | null {
  return subir(desde, (carpeta) => es(join(carpeta, MARCA_DE_GIT), "archivo")
    || (esCarpetaDeGit(join(carpeta, MARCA_DE_GIT)) ?? encimaDe(instancia, carpeta)));
}

function canonica(ruta: string): string {
  const absoluta = resolve(ruta);
  try {
    return realpathSync.native(absoluta);
  } catch {
    const padre = dirname(absoluta);
    return padre === absoluta ? absoluta : join(canonica(padre), basename(absoluta));
  }
}

function comparable(ruta: string): string {
  return process.platform === "win32" ? ruta.toLowerCase() : ruta;
}

function dentro(raiz: string, ruta: string): boolean {
  const relativa = relative(comparable(raiz), comparable(ruta));
  return relativa === "" || (!isAbsolute(relativa) && relativa.split(sep)[0] !== "..");
}

function skillsDeLaInstancia(evento: EventoDePi, ctx: Partial<ContextoDePi>): { skillPaths: string[] } | undefined {
  try {
    if (typeof ctx.isProjectTrusted !== "function" || ctx.isProjectTrusted() !== true) {
      return undefined;
    }
    const desde = typeof ctx.cwd === "string" && ctx.cwd !== "" ? ctx.cwd : evento.cwd;
    if (typeof desde !== "string" || desde === "") {
      return undefined;
    }
    const raiz = raizDeLaInstancia(desde);
    if (raiz === null) {
      return undefined;
    }
    const skills = join(raiz, SKILLS_DE_LA_INSTANCIA);
    return es(skills, "carpeta") ? { skillPaths: [skills] } : undefined;
  } catch {
    return undefined;
  }
}

function cwdDe(ctx: Partial<ContextoDePi>): string | null {
  try {
    return typeof ctx.cwd === "string" && ctx.cwd !== "" ? ctx.cwd : null;
  } catch {
    return null;
  }
}

function carpetasDeOddWs(plugin: string, hijo: boolean, ctx: Partial<ContextoDePi>): string[] {
  const cwd = cwdDe(ctx);
  const raiz = cwd === null ? null : raizDeLaInstancia(cwd);
  const delPlugin = join(plugin, SKILLS_DEL_PLUGIN);
  if (hijo) {
    return raiz === null ? [delPlugin] : [delPlugin, join(raiz, SKILLS_DE_LA_INSTANCIA)];
  }
  return cwd !== null && instanciaMasCercana(cwd) === null ? [delPlugin] : [];
}

function sinLasSkillsDeOddWs(evento: EventoDePi, ctx: Partial<ContextoDePi>, plugin: string, hijo: boolean): void {
  try {
    const opciones = evento.systemPromptOptions;
    const skills: unknown = esObjeto(opciones) ? opciones.skills : undefined;
    if (!Array.isArray(skills)) {
      return;
    }
    const raices = carpetasDeOddWs(plugin, hijo, ctx).flatMap((carpeta) => [resolve(carpeta), canonica(carpeta)]);
    if (raices.length === 0) {
      return;
    }
    const quedan = skills.filter((skill) => {
      const ruta = esObjeto(skill) && typeof skill.filePath === "string" && skill.filePath !== "" ? skill.filePath : null;
      return ruta === null || ![resolve(ruta), canonica(ruta)].some((candidata) => raices.some((raiz) => dentro(raiz, candidata)));
    });
    if (quedan.length !== skills.length) {
      skills.splice(0, skills.length, ...quedan);
    }
  } catch {
    return;
  }
}

export function registrar(pi: ApiDePi, plugin: string = PLUGIN, entorno: Record<string, string | undefined> = process.env): void {
  if (typeof entorno.CLAUDE_PLUGIN_ROOT !== "string" || entorno.CLAUDE_PLUGIN_ROOT === "") {
    entorno.CLAUDE_PLUGIN_ROOT = plugin;
  }
  const estado: Estado = { hijo: entorno[VARIABLE_DEL_HIJO] === "1", fijada: false, identidad: { agent: null, agentId: null }, continuado: false,
    herramientas: null };
  let deInicio = "";
  const iniciar = async (evento: EventoDePi, ctx: ContextoDePi): Promise<void> => {
    deInicio = "";
    if (!estado.hijo) {
      deInicio = await alIniciar(plugin, evento, ctx, estado);
    }
  };
  pi.on("tool_call", (evento: EventoDePi, ctx: ContextoDePi) => antesDeLaHerramienta(plugin, evento, ctx, estado));
  pi.on("tool_result", (evento: EventoDePi, ctx: ContextoDePi) => despuesDeLaHerramienta(plugin, evento, ctx, estado));
  pi.on("session_start", iniciar);
  pi.on("session_compact", iniciar);
  pi.on("resources_discover", (evento: EventoDePi, ctx: Partial<ContextoDePi>) =>
    estado.hijo ? undefined : skillsDeLaInstancia(evento, ctx ?? {}));
  pi.on("before_agent_start", async (evento: EventoDePi, ctx: ContextoDePi) => {
    fijarIdentidad(plugin, estado, evento, ctx);
    sinLasSkillsDeOddWs(evento, ctx ?? {}, plugin, estado.hijo);
    if (!estado.hijo) {
      await alEmpezarElTurnoDelPrincipal(plugin, evento, ctx, estado);
    }
    return alEmpezarElTurno(evento, deInicio);
  });
  pi.on("agent_before_settle", (evento: EventoDePi, ctx: ContextoDePi) => alAsentarse(plugin, evento, ctx, estado));
}

export default function (pi: ApiDePi): void {
  registrar(pi);
}
