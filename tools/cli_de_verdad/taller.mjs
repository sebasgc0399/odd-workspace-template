import { spawnSync } from "node:child_process";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { WINDOWS } from "./clis.mjs";

const HEREDADAS = /^(CLAUDE|ANTHROPIC|OPENAI|CODEX|GIT_|AI_AGENT|PI_|GENTLE_|ENGRAM_|GH_|GITHUB_|RUNNER_|ACTIONS_|NPM_|ODD_|CI$|NODE_OPTIONS)/i;
const PATH_AJENO = /windowsapps/i;

export function entorno(casa, modulos) {
  fs.mkdirSync(casa, { recursive: true });
  const env = Object.fromEntries(Object.entries(process.env).filter(([nombre]) => !HEREDADAS.test(nombre) && nombre.toUpperCase() !== "PATH"));
  const carpetas = (process.env.PATH ?? "").split(path.delimiter).filter((c) => c && !PATH_AJENO.test(c));
  if (modulos) carpetas.unshift(path.join(modulos, ".bin"));
  Object.assign(env, { PATH: carpetas.join(path.delimiter), HOME: casa, PYTHONDONTWRITEBYTECODE: "1" });
  if (WINDOWS) {
    const propia = (...partes) => {
      const carpeta = path.join(casa, ...partes);
      fs.mkdirSync(carpeta, { recursive: true });
      return carpeta;
    };
    const sistema = path.join(casa, "gitconfig-del-sistema");
    fs.writeFileSync(sistema, "");
    Object.assign(env, { USERPROFILE: casa, APPDATA: propia("AppData", "Roaming"), LOCALAPPDATA: propia("AppData", "Local"), TEMP: propia("AppData", "Local", "Temp"),
      TMP: propia("AppData", "Local", "Temp"), GIT_CONFIG_SYSTEM: sistema, PYTHONIOENCODING: "utf-8" });
  }
  fs.writeFileSync(path.join(casa, ".gitconfig"), "[user]\n\tname = Prueba\n\temail = prueba@example.invalid\n[init]\n\tdefaultBranch = main\n[core]\n\tautocrlf = false\n");
  return env;
}

export function mandar(programa, args, cwd, env) {
  const r = spawnSync(programa, args, { cwd, env, encoding: "utf8", windowsHide: true, stdio: ["ignore", "pipe", "pipe"], timeout: 300000 });
  return { codigo: r.status ?? String(r.error ?? r.signal), salida: `${r.stdout ?? ""}${r.stderr ?? ""}` };
}

export function git(repo, env, ...args) {
  const r = mandar("git", ["-C", repo, ...args], undefined, env);
  if (r.codigo !== 0) throw new Error(`git ${args.join(" ")} en ${repo}: ${r.salida}`);
  return r.salida.trim();
}

export function poner(archivo, texto) {
  fs.mkdirSync(path.dirname(archivo), { recursive: true });
  fs.writeFileSync(archivo, texto);
}

export const leer = (archivo) => (fs.existsSync(archivo) ? fs.readFileSync(archivo, "utf8") : null);

export function borrar(archivo) {
  if (fs.existsSync(archivo)) fs.unlinkSync(archivo);
  if (fs.existsSync(archivo)) throw new Error(`no se pudo borrar ${archivo}`);
}

const CODIGO = {
  py: (i) => [`src/modulo${i}.py`, `def suma${i}(x):\n    return x + ${i}\n`],
  ts: (i) => [`src/modulo${i}.ts`, `export function suma${i}(x: number): number {\n  return x + ${i};\n}\n`],
};

export class Taller {
  constructor(raiz, env, familia = "tienda") {
    this.raiz = raiz;
    this.env = env;
    this.ws = path.join(raiz, `${familia}-ws`);
    this.api = path.join(raiz, `${familia}-api`);
    this.web = path.join(raiz, `${familia}-web`);
    this.remoto = path.join(raiz, "remotos", `${familia}-api.git`);
  }

  crear() {
    fs.mkdirSync(this.ws, { recursive: true });
    for (const [repo, lenguaje] of [[this.api, "py"], [this.web, "ts"]]) {
      for (let i = 1; i <= 6; i += 1) {
        const [archivo, texto] = CODIGO[lenguaje](i);
        poner(path.join(repo, archivo), texto);
      }
      if (lenguaje === "py") poner(path.join(repo, "src", "viejo.py"), "def viejo():\n    print(0)\n");
      poner(path.join(repo, ".gitignore"), "node_modules/\ntmp/\n");
      poner(path.join(repo, "LEEME.md"), "hola\n");
      git(repo, this.env, "init", "-q");
      git(repo, this.env, "add", "-A");
      git(repo, this.env, "commit", "-q", "-m", "feat: base");
    }
    fs.mkdirSync(this.remoto, { recursive: true });
    git(this.remoto, this.env, "init", "-q", "--bare");
    git(this.api, this.env, "remote", "add", "origin", this.remoto);
    git(this.api, this.env, "push", "-q", "-u", "origin", "main");
  }

  divergir() {
    git(this.api, this.env, "commit", "-q", "--amend", "--allow-empty", "-m", `feat: base ${Date.now()}`);
    poner(path.join(this.api, "LEEME.md"), "sin commitear\n");
  }

  enElRemoto() {
    return git(this.remoto, this.env, "rev-parse", "main");
  }

  sinCommitear() {
    return leer(path.join(this.api, "LEEME.md")) === "sin commitear\n";
  }

  limpiar() {
    for (const repo of [this.api, this.web]) {
      git(repo, this.env, "checkout", "-q", "--", ".");
      for (const linea of git(repo, this.env, "status", "--porcelain", "-uall").split("\n").filter((l) => l.startsWith("??"))) {
        const suelto = linea.slice(3).replace(/^"|"$/g, "");
        if (!suelto.startsWith(".claude/")) borrar(path.join(repo, suelto));
      }
    }
  }
}

export function pathSinPython(env, destino, python = null) {
  if (WINDOWS) {
    const quedan = env.PATH.split(path.delimiter).filter((c) => !fs.existsSync(path.join(c, "python.exe")) && !fs.existsSync(path.join(c, "python3.exe")));
    return quedan.join(path.delimiter);
  }
  fs.mkdirSync(destino, { recursive: true });
  for (const carpeta of env.PATH.split(path.delimiter)) {
    if (!fs.existsSync(carpeta)) continue;
    for (const nombre of fs.readdirSync(carpeta)) {
      const enlace = path.join(destino, nombre);
      if (/^python/i.test(nombre) || fs.existsSync(enlace)) continue;
      try { fs.symlinkSync(path.join(carpeta, nombre), enlace); } catch { continue; }
    }
  }
  if (python) fs.symlinkSync(python, path.join(destino, "python3"));
  return destino;
}

export const temporal = () => os.tmpdir();
