import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { parseArgs } from "node:util";
import { Corrida, correrCasos } from "./casos.mjs";
import { CLIS } from "./clis.mjs";
import { Modelo } from "./modelo.mjs";
import { entorno } from "./taller.mjs";

const { values: opciones, positionals: [nombre] } = parseArgs({ allowPositionals: true, options: {
  casa: { type: "string" }, salida: { type: "string" }, modulos: { type: "string" }, casos: { type: "string" }, publicado: { type: "string" } } });
if (!CLIS[nombre] || !opciones.casa || !opciones.salida) {
  console.error(`uso: node correr.mjs <${Object.keys(CLIS).join(" | ")}> --casa <carpeta nueva> --salida <carpeta> [--casos 3,4] [--modulos <node_modules>] [--publicado <etiqueta>]`);
  process.exit(2);
}
const casa = path.resolve(opciones.casa), salida = path.resolve(opciones.salida);
if (fs.existsSync(casa)) {
  console.error(`${casa} ya existe: la casa tiene que ser nueva`);
  process.exit(2);
}
fs.mkdirSync(salida, { recursive: true });
const modelo = new Modelo();
await modelo.abrir();
const modulos = opciones.modulos && path.resolve(opciones.modulos);
const env = entorno(casa, modulos);
const montar = (raiz, suyo) => {
  const cli = new CLIS[nombre]({ casa: raiz, env: suyo, url: modelo.url, modulos });
  cli.preparar();
  return cli;
};
const cli = montar(casa, env);
const alTerminar = (caso) => {
  console.log(`\n${String(caso.numero).padStart(3)}. ${caso.titulo}: ${caso.estado.toUpperCase()} (${(caso.ms / 1000).toFixed(1)} s)`);
  for (const c of caso.comprobaciones) console.log(`     ${c.bien ? "bien" : "MAL "} [${c.tipo}] ${c.nombre}${c.bien ? "" : `\n          ${c.detalle}`}`);
  for (const nota of caso.notas) console.log(`     nota: ${nota}`);
};
const otraCasa = () => montar(`${casa}-publicada`, entorno(`${casa}-publicada`, modulos));
const fuente = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..", "..");
const corrida = new Corrida({ cli, modelo, env, casa, fuente, publicado: opciones.publicado, otraCasa, alTerminar });
const version = (await cli.cli(cli.version, casa)).salida.trim();
console.log(`${nombre} ${version} en ${process.platform} ${process.arch}`);
await correrCasos(corrida, opciones.casos?.split(",").map(Number));
modelo.cerrar();

const lineas = [`## ${nombre} ${version} en ${process.platform}`, "", "| Caso | Resultado | Segundos |", "|---|---|---|"];
for (const caso of corrida.casos) lineas.push(`| ${caso.numero}. ${caso.titulo} | ${caso.estado} | ${(caso.ms / 1000).toFixed(0)} |`);
for (const raro of modelo.raros) console.log(`\nMODELO: ${raro}`);
const malas = corrida.casos.flatMap((caso) => caso.comprobaciones.filter((c) => !c.bien).map((c) => `- **${caso.numero}** (${c.tipo}) ${c.nombre}: \`${c.detalle.replaceAll("`", "'").slice(0, 600)}\``));
if (malas.length) lineas.push("", ...malas);
fs.writeFileSync(path.join(salida, `${nombre}.md`), lineas.join("\n") + "\n");
fs.writeFileSync(path.join(salida, `${nombre}.json`), JSON.stringify({ nombre, version, sistema: process.platform, casos: corrida.casos, sesiones: corrida.sesiones, raros: modelo.raros }, null, 1));
if (process.env.GITHUB_STEP_SUMMARY) fs.appendFileSync(process.env.GITHUB_STEP_SUMMARY, lineas.join("\n") + "\n");
process.exitCode = corrida.casos.every((caso) => caso.estado === "pasa") ? 0 : 1;
