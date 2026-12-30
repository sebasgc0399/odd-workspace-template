// node render.mjs <archivo.html> <idioma> <salida.png> [ancho]
// Después: python optimizar.py <salida.png>. El ancho es 800; solo la tarjeta del banner usa 600.
// CHROME es la ruta de un chrome-headless-shell (probado con el 158). El Chrome 159 de escritorio, en Windows,
// terminó sin error y sin escribir nada. Dos pasadas: la primera mide el alto; la segunda captura al doble.
import { execFileSync } from "node:child_process";
import { mkdtempSync, rmSync } from "node:fs";
import { tmpdir } from "node:os";
import { join, resolve } from "node:path";
import { pathToFileURL } from "node:url";

const [html, idioma = "es", salida, ancho = "800"] = process.argv.slice(2);
const chrome = process.env.CHROME;
if (!html || !salida || !chrome) throw new Error("Uso: CHROME=<ruta> node render.mjs <archivo.html> <idioma> <salida.png> [ancho]");
const direccion = `${pathToFileURL(resolve(html))}?lang=${idioma}`;
const perfil = mkdtempSync(join(tmpdir(), "ilustracion-"));
const correr = (...extra) => execFileSync(chrome, ["--headless=new", "--disable-gpu", "--hide-scrollbars",
  "--allow-file-access-from-files", `--user-data-dir=${perfil}`, "--virtual-time-budget=4000", ...extra, direccion],
  { encoding: "utf8", stdio: ["ignore", "pipe", "ignore"] });
try {
  const alto = correr(`--window-size=${ancho},600`, "--dump-dom").match(/data-alto="(\d+)"/)?.[1];
  if (!alto) throw new Error("La página no avisó su alto: ¿cargaron los textos y las fuentes?");
  correr("--force-device-scale-factor=2", `--window-size=${ancho},${alto}`, `--screenshot=${resolve(salida)}`);
  console.log(`${salida}: ${ancho}x${alto}, al doble`);
} finally {
  rmSync(perfil, { recursive: true, force: true, maxRetries: 5, retryDelay: 200 });
}
