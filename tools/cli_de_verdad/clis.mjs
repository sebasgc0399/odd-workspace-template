import { spawn } from "node:child_process";
import fs from "node:fs";
import path from "node:path";

export const WINDOWS = process.platform === "win32";
export const MERCADO = JSON.parse(fs.readFileSync(new URL("../../.claude-plugin/marketplace.json", import.meta.url), "utf8")).name;
const PLAZO = 240000;
const DE_FUERA = "Allow access outside the session worktree?";

export function correr(programa, args, { cwd, env, plazo = PLAZO } = {}) {
  return new Promise((listo) => {
    const inicio = Date.now();
    const hijo = spawn(programa, args, { cwd, env, stdio: ["ignore", "pipe", "pipe"], windowsHide: true });
    const salida = [], error = [];
    hijo.stdout.on("data", (p) => salida.push(p));
    hijo.stderr.on("data", (p) => error.push(p));
    const reloj = setTimeout(() => hijo.kill("SIGKILL"), plazo);
    const fin = (codigo) => {
      clearTimeout(reloj);
      listo({ codigo, salida: Buffer.concat(salida).toString("utf8"), error: Buffer.concat(error).toString("utf8"), ms: Date.now() - inicio });
    };
    hijo.on("error", (e) => { error.push(Buffer.from(String(e))); fin(-1); });
    hijo.on("close", (codigo, senal) => fin(codigo ?? senal));
  });
}

class PorLineas {
  constructor(programa, args, { cwd, env }) {
    this.hijo = spawn(programa, args, { cwd, env, stdio: ["pipe", "pipe", "pipe"], windowsHide: true });
    this.cola = [];
    this.esperas = [];
    this.error = "";
    this.cerrado = false;
    let resto = "";
    this.hijo.stdout.setEncoding("utf8");
    this.hijo.stdout.on("data", (parte) => {
      const lineas = (resto + parte).split("\n");
      resto = lineas.pop();
      for (const linea of lineas) if (linea.trim()) this.llega(linea);
    });
    this.hijo.stderr.setEncoding("utf8");
    this.hijo.stderr.on("data", (parte) => { this.error += parte; });
    this.hijo.stdin.on("error", () => undefined);
    this.hijo.on("error", (e) => { this.error += String(e); });
    this.hijo.on("close", () => { this.cerrado = true; this.llega(null); });
  }

  llega(linea) {
    let mensaje = null;
    if (linea !== null) {
      try { mensaje = JSON.parse(linea); } catch { mensaje = { crudo: linea }; }
    }
    const espera = this.esperas.shift();
    if (espera) espera(mensaje);
    else this.cola.push(mensaje);
  }

  enviar(mensaje) {
    this.hijo.stdin.write(JSON.stringify(mensaje) + "\n");
  }

  async hasta(prueba, atender, plazo = PLAZO) {
    const fin = Date.now() + plazo;
    for (;;) {
      let mensaje;
      if (this.cola.length) mensaje = this.cola.shift();
      else {
        const falta = fin - Date.now();
        if (falta <= 0 || this.cerrado) return null;
        mensaje = await new Promise((listo) => {
          const espera = (m) => { clearTimeout(reloj); listo(m); };
          const reloj = setTimeout(() => { this.esperas = this.esperas.filter((e) => e !== espera); listo(undefined); }, falta);
          this.esperas.push(espera);
        });
      }
      if (mensaje === undefined || mensaje === null) return null;
      atender(mensaje);
      if (prueba(mensaje)) return mensaje;
    }
  }

  async cerrar() {
    if (this.cerrado) return;
    const cierre = new Promise((listo) => this.hijo.on("close", listo));
    this.hijo.stdin.end();
    const reloj = setTimeout(() => this.hijo.kill("SIGKILL"), 3000);
    await cierre;
    clearTimeout(reloj);
  }
}

function carpetaDelPlugin(cache) {
  const versiones = fs.existsSync(cache) ? fs.readdirSync(cache).sort() : [];
  return versiones.length ? path.join(cache, versiones.at(-1)) : null;
}

export class ClaudeCode {
  nombre = "claude-code";
  host = "claude-code";
  mercado = MERCADO;
  skill = (nombre) => `/odd-ws:${nombre}`;
  version = ["--version"];

  constructor({ casa, env, url, modulos }) {
    this.casa = casa;
    this.config = path.join(casa, ".claude");
    this.programa = modulos ? path.join(modulos, "@anthropic-ai", "claude-code", "bin", "claude.exe") : "claude";
    this.env = { ...env, ANTHROPIC_BASE_URL: url, ANTHROPIC_API_KEY: "falsa", DISABLE_AUTOUPDATER: "1", CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC: "1",
      ...(WINDOWS ? { CLAUDE_CONFIG_DIR: this.config } : {}) };
  }

  preparar() {
    fs.mkdirSync(this.config, { recursive: true });
  }

  cli(args, cwd, env = {}) {
    return correr(this.programa, args, { cwd, env: { ...this.env, ...env } });
  }

  get id() {
    return `odd-ws@${this.mercado}`;
  }

  comandosDeInstalar(fuente) {
    return [["plugin", "marketplace", "add", fuente], ["plugin", "install", this.id, "--scope", "project"]];
  }

  get instalarEnUnClon() {
    return [["plugin", "install", this.id, "--scope", "project"]];
  }

  async quitar(cwd, corre) {
    for (const donde of JSON.parse((await this.cli(["plugin", "list", "--json"], cwd)).salida).filter((p) => p.id === this.id)) {
      await corre(["plugin", "uninstall", this.id, "--scope", donde.scope], donde.projectPath);
    }
    await corre(["plugin", "marketplace", "remove", this.mercado], cwd);
  }

  restos() {
    return [path.join(this.config, "plugins", "cache", this.mercado)];
  }

  async lista(cwd) {
    const r = await this.cli(["plugin", "list", "--json"], cwd);
    let datos = [];
    try { datos = JSON.parse(r.salida); } catch { return { esta: false, crudo: r.salida + r.error }; }
    const suyos = (Array.isArray(datos) ? datos : datos.installed ?? []).filter((p) => (p.id ?? p.name) === this.id);
    return { esta: suyos.some((p) => p.enabled !== false), crudo: JSON.stringify(suyos) };
  }

  plugin() {
    return carpetaDelPlugin(path.join(this.config, "plugins", "cache", this.mercado, "odd-ws"));
  }

  async sesion({ cwd, prompt, env = {}, apagado = false, modo = "bypassPermissions" }) {
    const args = ["-p", prompt, "--output-format", "stream-json", "--verbose", "--include-hook-events", "--permission-mode", modo, "--model", "sonnet"];
    if (modo === "bypassPermissions") args.push("--dangerously-skip-permissions");
    else args.push("--allowedTools", "Bash,Write,Edit");
    if (apagado) args.push("--settings", JSON.stringify({ enabledPlugins: { [this.id]: false } }));
    const r = await this.cli(args, cwd, env);
    const hooks = [], avisos = [];
    let plugins = [];
    for (const linea of r.salida.split("\n")) {
      let e;
      try { e = JSON.parse(linea); } catch { if (linea.trim()) avisos.push(linea); continue; }
      if (e.type === "system" && e.subtype === "init") plugins = (e.plugins ?? []).map((p) => p.name);
      else if (e.subtype === "hook_response") {
        hooks.push({ evento: e.hook_event, bien: e.exit_code === 0, codigo: e.exit_code, texto: [e.stdout, e.stderr].filter(Boolean).join("\n") || e.output || "" });
      } else if (e.type === "result" && e.is_error) avisos.push(`resultado con error: ${e.result ?? e.subtype}`);
    }
    if (r.error.trim()) avisos.push(r.error.trim());
    return { hooks, avisos, codigo: r.codigo, cargo: plugins.includes("odd-ws"), ms: r.ms, crudo: r.salida };
  }
}

export class Codex {
  nombre = "codex";
  host = "codex";
  mercado = MERCADO;
  skill = (nombre) => `$odd-ws:${nombre}`;
  version = ["--version"];

  constructor({ casa, env, url, modulos }) {
    this.config = path.join(casa, ".codex");
    this.programa = modulos ? process.execPath : "codex";
    this.antes = modulos ? [path.join(modulos, "@openai", "codex", "bin", "codex.js")] : [];
    this.url = url;
    this.env = { ...env, LLAVE_FALSA: "falsa", ...(WINDOWS ? { CODEX_HOME: this.config } : {}) };
  }

  preparar() {
    fs.mkdirSync(this.config, { recursive: true });
    fs.writeFileSync(path.join(this.config, "config.toml"), ['model = "gpt-5.5"', 'model_provider = "falso"', 'approval_policy = "never"',
      'sandbox_mode = "danger-full-access"', "check_for_update_on_startup = false", "", "[model_providers.falso]", 'name = "falso"',
      `base_url = "${this.url}/v1"`, 'wire_api = "responses"', 'env_key = "LLAVE_FALSA"', "request_max_retries = 0", "stream_max_retries = 0", "",
      "[analytics]", "enabled = false", ""].join("\n"));
  }

  cli(args, cwd, env = {}) {
    return correr(this.programa, [...this.antes, ...args], { cwd, env: { ...this.env, ...env } });
  }

  get id() {
    return `odd-ws@${this.mercado}`;
  }

  comandosDeInstalar(fuente) {
    return [["plugin", "marketplace", "add", fuente], ["plugin", "add", this.id]];
  }

  async quitar(cwd, corre) {
    await corre(["plugin", "remove", this.id], cwd);
    await corre(["plugin", "marketplace", "remove", this.mercado], cwd);
  }

  restos() {
    return [];
  }

  async lista(cwd) {
    const r = await this.cli(["plugin", "list"], cwd);
    const linea = (r.salida + r.error).split("\n").find((l) => l.includes(this.id)) ?? "";
    return { esta: linea !== "" && !/not installed/i.test(linea), crudo: linea || (r.salida + r.error).slice(0, 400) };
  }

  plugin() {
    return carpetaDelPlugin(path.join(this.config, "plugins", "cache", this.mercado, "odd-ws"));
  }

  async servidor(cwd, env) {
    const app = new PorLineas(this.programa, [...this.antes, "app-server"], { cwd, env: { ...this.env, ...env } });
    let id = 0;
    app.pedir = async (method, params, atender = () => undefined) => {
      const mio = ++id;
      app.enviar({ id: mio, method, params });
      const r = await app.hasta((m) => m.id === mio && m.method === undefined, atender);
      if (r === null) throw new Error(`codex app-server no contestó ${method}: ${app.error.slice(-600)}`);
      if (r.error) throw new Error(`codex app-server rechazó ${method}: ${JSON.stringify(r.error).slice(0, 600)}`);
      return r.result;
    };
    await app.pedir("initialize", { clientInfo: { name: "cli_de_verdad", version: "1" }, capabilities: { experimentalApi: true } });
    app.enviar({ method: "initialized" });
    return app;
  }

  async confiar(cwd) {
    const app = await this.servidor(cwd, {});
    try {
      const r = await app.pedir("hooks/list", { cwds: [cwd] });
      const suyos = r.data.flatMap((d) => d.hooks).filter((h) => h.key.startsWith(this.id));
      const estado = Object.fromEntries(suyos.filter((h) => h.trustStatus !== "trusted").map((h) => [h.key, { trusted_hash: h.currentHash }]));
      await app.pedir("config/batchWrite", { edits: [{ keyPath: "hooks.state", value: estado, mergeStrategy: "upsert" },
        { keyPath: "projects", value: { [fs.realpathSync.native(cwd)]: { trust_level: "trusted" } }, mergeStrategy: "upsert" }], reloadUserConfig: true });
      return suyos.length;
    } finally {
      await app.cerrar();
    }
  }

  async sesion({ cwd, prompt, env = {}, apagado = false }) {
    const inicio = Date.now();
    const hooks = [], avisos = [], crudo = [];
    const guardado = path.join(this.config, "config.toml");
    const antes = fs.readFileSync(guardado, "utf8");
    if (apagado) fs.writeFileSync(guardado, antes.replace(new RegExp(`(\\[plugins\\."${this.id}"\\]\\s*enabled = )true`), "$1false"));
    const app = await this.servidor(cwd, env);
    const atender = (m) => {
      crudo.push(JSON.stringify(m).slice(0, 4000));
      if (m.id !== undefined && m.method) app.enviar({ id: m.id, result: { decision: "accept" } });
      else if (m.method === "hook/completed") {
        const h = m.params.run;
        hooks.push({ evento: h.eventName, bien: h.status === "completed", codigo: h.status, texto: h.entries.map((e) => `[${e.kind}] ${e.text}`).join("\n") });
      } else if (["error", "warning", "configWarning"].includes(m.method)) avisos.push(`${m.method}: ${JSON.stringify(m.params).slice(0, 600)}`);
    };
    let codigo = "sin turno";
    try {
      const r = await app.pedir("thread/start", { approvalPolicy: "never", sandbox: "danger-full-access" }, atender);
      await app.pedir("turn/start", { threadId: r.thread.id, input: [{ type: "text", text: prompt }] }, atender);
      const fin = await app.hasta((m) => m.method === "turn/completed", atender);
      codigo = fin === null ? "el turno no terminó" : fin.params.turn.status;
      await app.hasta(() => false, atender, 300);
    } catch (error) {
      avisos.push(String(error));
    } finally {
      await app.cerrar();
      if (apagado) fs.writeFileSync(guardado, antes);
    }
    return { hooks, avisos, codigo, cargo: hooks.length > 0, ms: Date.now() - inicio, crudo: crudo.join("\n") };
  }
}

export class GentleShell {
  nombre = "gentle-shell";
  host = "pi";
  skill = (nombre) => `/skill:${nombre}`;
  version = ["--version"];

  carpeta = [".gentle-shell", "agent"];
  comando = "gentle-shell";
  modulo = ["gentle-pi", "bin", "gentle-shell.mjs"];
  separador = ["--"];

  constructor(donde) {
    Object.assign(this, donde);
  }

  preparar() {
    const { casa, env, modulos, url } = this;
    this.agente = path.join(casa, ...this.carpeta);
    this.programa = modulos ? process.execPath : this.comando;
    this.antes = modulos ? [path.join(modulos, ...this.modulo)] : [];
    this.env = { ...env, PI_SKIP_VERSION_CHECK: "1", PI_TELEMETRY: "0", GENTLE_AI_TELEMETRY: "0", GENTLE_SHELL_NO_AUTO_SETUP: "1", GENTLE_SHELL_SKIP_STARTUP_UPDATE: "1",
      ENGRAM_STARTUP_POLICY: "disabled", ENGRAM_URL: "http://127.0.0.1:9", ENGRAM_DATA_DIR: path.join(casa, ".engram") };
    fs.mkdirSync(this.agente, { recursive: true });
    fs.writeFileSync(path.join(this.agente, "models.json"), JSON.stringify({ providers: { falso: { baseUrl: `${url}/v1`, api: "openai-responses", apiKey: "falsa",
      models: [{ id: "falso-1", contextWindow: 200000, maxTokens: 8000 }] } } }));
    fs.writeFileSync(path.join(this.agente, "settings.json"), JSON.stringify({ defaultProvider: "falso", defaultModel: "falso-1" }));
  }

  cli(args, cwd, env = {}) {
    return correr(this.programa, [...this.antes, ...args], { cwd, env: { ...this.env, ...env } });
  }

  comandosDeInstalar(fuente, etiqueta) {
    this.fuente = etiqueta ? `git:github.com/${fuente}@${etiqueta}` : fuente;
    return [["install", this.fuente]];
  }

  async quitar(cwd, corre) {
    await corre(["remove", this.fuente], cwd);
  }

  restos() {
    return [];
  }

  async lista(cwd) {
    const r = await this.cli(["list"], cwd);
    return { esta: /odd-ws/.test(r.salida) || r.salida.includes(path.basename(this.fuente ?? "odd-ws")), crudo: (r.salida + r.error).trim().slice(0, 600) };
  }

  plugin() {
    const [, dominio, ruta] = /^git:([^/]+)\/(.+)@[^@]+$/.exec(this.fuente ?? "") ?? [];
    return dominio ? path.join(this.agente, "git", dominio, ruta, "plugin") : this.fuente ? path.join(this.fuente, "plugin") : null;
  }

  async sesion({ cwd, prompt, env = {}, apagado = false }) {
    const inicio = Date.now();
    const hooks = [], avisos = [], crudo = [];
    const guardado = path.join(this.agente, "settings.json");
    const antes = fs.readFileSync(guardado, "utf8");
    if (apagado) fs.writeFileSync(guardado, JSON.stringify({ ...JSON.parse(antes), packages: [] }));
    const pi = new PorLineas(this.programa, [...this.antes, ...this.separador, "--mode", "rpc"], { cwd, env: { ...this.env, ...env } });
    const atender = (m) => {
      if (m.type !== "message_update") crudo.push(JSON.stringify(m).slice(0, 4000));
      if (m.type === "extension_ui_request" && ["confirm", "select", "input", "editor"].includes(m.method)) {
        const si = m.method === "confirm" && m.title === DE_FUERA;
        hooks.push({ evento: "pregunta", bien: true, codigo: si ? "si" : "no", texto: `${m.title}\n${m.message ?? ""}` });
        pi.enviar({ type: "extension_ui_response", id: m.id, ...(m.method === "confirm" ? { confirmed: si } : { cancelled: true }) });
      } else if (m.type === "extension_error") avisos.push(`extension_error: ${JSON.stringify(m).slice(0, 600)}`);
      else if (m.type === "extension_ui_request" && m.method === "notify") avisos.push(`${m.notifyType}: ${m.message}`);
    };
    let codigo;
    try {
      pi.enviar({ type: "prompt", message: prompt });
      const fin = await pi.hasta((m) => m.type === "agent_settled" || (m.type === "response" && m.command === "prompt" && !m.success), atender);
      codigo = fin === null ? `sin cierre: ${pi.error.slice(-600)}` : fin.type;
      await pi.hasta(() => false, atender, 300);
    } finally {
      await pi.cerrar();
      if (apagado) fs.writeFileSync(guardado, antes);
    }
    return { hooks, avisos, codigo, cargo: !apagado, ms: Date.now() - inicio, crudo: crudo.join("\n") };
  }
}

export class Pi extends GentleShell {
  nombre = "pi";
  carpeta = [".pi", "agent"];
  comando = "pi";
  modulo = ["@earendil-works", "pi-coding-agent", "dist", "bundle", "cli.js"];
  separador = [];
}

export const CLIS = { "claude-code": ClaudeCode, codex: Codex, "gentle-shell": GentleShell, pi: Pi };
