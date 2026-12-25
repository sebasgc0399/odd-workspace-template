import http from "node:http";

const MARCA = /GUION:([A-Za-z0-9_.-]+)/g;
const LLAMADAS_DEL_AGENTE = new Set(["function_call", "custom_tool_call", "local_shell_call"]);
const SALIDAS = new Set(["function_call_output", "custom_tool_call_output", "local_shell_call_output"]);

function texto(contenido) {
  if (typeof contenido === "string") return contenido;
  if (Array.isArray(contenido)) return contenido.map(texto).filter(Boolean).join("\n");
  if (contenido && typeof contenido === "object") return contenido.text ?? (contenido.content === undefined ? "" : texto(contenido.content));
  return "";
}

function deAnthropic(cuerpo) {
  const entradas = [{ rol: "sistema", texto: texto(cuerpo.system) }];
  for (const mensaje of cuerpo.messages ?? []) {
    if (mensaje.role === "assistant") {
      const usos = Array.isArray(mensaje.content) ? mensaje.content.filter((b) => b.type === "tool_use") : [];
      entradas.push({ rol: "agente", texto: usos.length ? JSON.stringify(usos[0].input) : texto(mensaje.content) });
      continue;
    }
    if (typeof mensaje.content === "string") {
      entradas.push({ rol: mensaje.role === "user" ? "usuario" : "sistema", texto: mensaje.content });
      continue;
    }
    for (const bloque of mensaje.content ?? []) {
      if (bloque.type === "tool_result") entradas.push({ rol: "resultado", texto: texto(bloque.content), error: bloque.is_error === true });
      else entradas.push({ rol: mensaje.role === "user" ? "usuario" : "sistema", texto: texto(bloque) });
    }
  }
  return entradas;
}

function deResponses(cuerpo) {
  const crudas = typeof cuerpo.input === "string" ? [{ role: "user", content: cuerpo.input }] : cuerpo.input ?? [];
  const entradas = [{ rol: "sistema", texto: texto(cuerpo.instructions) }];
  for (const item of crudas) {
    if (LLAMADAS_DEL_AGENTE.has(item.type)) entradas.push({ rol: "agente", texto: item.arguments ?? item.input ?? JSON.stringify(item) });
    else if (SALIDAS.has(item.type)) entradas.push({ rol: "resultado", texto: texto(item.output) });
    else if (item.role === "assistant") entradas.push({ rol: "agente", texto: texto(item.content) });
    else if (item.role === "user") entradas.push({ rol: "usuario", texto: texto(item.content) });
    else if (item.role) entradas.push({ rol: "sistema", texto: texto(item.content) });
  }
  return entradas;
}

function herramientas(cuerpo) {
  const halladas = new Map();
  const recorrer = (lista) => {
    for (const h of lista ?? []) {
      if (h.type === "namespace") recorrer(h.tools);
      else halladas.set(h.name ?? h.type, h.type);
    }
  };
  recorrer(cuerpo.tools);
  for (const item of Array.isArray(cuerpo.input) ? cuerpo.input : []) if (item?.type === "additional_tools") recorrer(item.tools);
  return halladas;
}

function parche(paso) {
  if (paso.escribir) {
    const lineas = paso.contenido.replace(/\n$/, "").split("\n").map((l) => "+" + l).join("\n");
    return `*** Begin Patch\n*** Add File: ${paso.escribir}\n${lineas}\n*** End Patch`;
  }
  return `*** Begin Patch\n*** Update File: ${paso.editar}\n@@\n-${paso.viejo}\n${paso.nuevo.split("\n").map((l) => "+" + l).join("\n")}\n*** End Patch`;
}

function llamada(paso, tiene) {
  const fn = (nombre, args) => ({ nombre, args });
  const libre = (nombre, entrada) => ({ nombre, entrada });
  const enCodigo = tiene.get("exec") === "custom";
  if (paso.sh !== undefined) {
    if (tiene.has("Bash")) return fn("Bash", { command: paso.sh, description: "Paso de la prueba", timeout: 300000 });
    if (enCodigo) {
      const args = JSON.stringify({ cmd: paso.sh, yield_time_ms: 30000 });
      return libre("exec", `const r = await tools.exec_command(${args});\ntext(typeof r === 'string' ? r : JSON.stringify(r));`);
    }
    if (tiene.has("shell_command")) return fn("shell_command", { command: paso.sh, timeout_ms: 300000 });
    if (tiene.has("exec_command")) return fn("exec_command", { cmd: paso.sh, yield_time_ms: 30000 });
    if (tiene.has("bash")) return fn("bash", { command: paso.sh });
  } else if (paso.escribir || paso.editar) {
    if (tiene.has("Write") && paso.escribir) return fn("Write", { file_path: paso.escribir, content: paso.contenido });
    if (tiene.has("Edit")) return fn("Edit", { file_path: paso.editar, old_string: paso.viejo, new_string: paso.nuevo });
    if (enCodigo) return libre("exec", `const r = await tools.apply_patch(${JSON.stringify(parche(paso))});\ntext(typeof r === 'string' ? r : JSON.stringify(r));`);
    if (tiene.has("apply_patch")) return libre("apply_patch", parche(paso));
    if (tiene.has("write") && paso.escribir) return fn("write", { path: paso.escribir, content: paso.contenido });
    if (tiene.has("edit")) return fn("edit", { path: paso.editar, edits: [{ oldText: paso.viejo, newText: paso.nuevo }] });
  } else if (paso.leer) {
    if (tiene.has("Read")) return fn("Read", { file_path: paso.leer });
    if (tiene.has("read")) return fn("read", { path: paso.leer });
  }
  return null;
}

function eventosDeAnthropic(n, modelo, respuesta) {
  const uso = { input_tokens: 100, output_tokens: 1, cache_creation_input_tokens: 0, cache_read_input_tokens: 0 };
  const bloque = respuesta.texto !== undefined ? { type: "text", text: "" } : { type: "tool_use", id: `toolu_${n}`, name: respuesta.nombre, input: {} };
  const delta = respuesta.texto !== undefined ? { type: "text_delta", text: respuesta.texto }
    : { type: "input_json_delta", partial_json: JSON.stringify(respuesta.args) };
  return [
    ["message_start", { message: { id: `msg_${n}`, type: "message", role: "assistant", model: modelo, content: [], stop_reason: null, stop_sequence: null, usage: uso } }],
    ["content_block_start", { index: 0, content_block: bloque }],
    ["content_block_delta", { index: 0, delta }],
    ["content_block_stop", { index: 0 }],
    ["message_delta", { delta: { stop_reason: respuesta.texto !== undefined ? "end_turn" : "tool_use", stop_sequence: null }, usage: { output_tokens: 5 } }],
    ["message_stop", {}],
  ];
}

function eventosDeResponses(n, respuesta) {
  const uso = { input_tokens: 100, output_tokens: 5, total_tokens: 105, input_tokens_details: { cached_tokens: 0 }, output_tokens_details: { reasoning_tokens: 0 } };
  const eventos = [["response.created", { response: { id: `r${n}`, status: "in_progress", output: [] } }]];
  let item;
  if (respuesta.texto !== undefined) {
    const parte = { type: "output_text", text: respuesta.texto, annotations: [] };
    item = { type: "message", id: `m_${n}`, role: "assistant", status: "completed", content: [parte] };
    const donde = { output_index: 0, item_id: item.id, content_index: 0 };
    eventos.push(["response.output_item.added", { output_index: 0, item: { ...item, content: [], status: "in_progress" } }],
      ["response.content_part.added", { ...donde, part: { ...parte, text: "" } }], ["response.output_text.delta", { ...donde, delta: respuesta.texto }],
      ["response.output_text.done", { ...donde, text: respuesta.texto }], ["response.content_part.done", { ...donde, part: parte }]);
  } else if (respuesta.entrada !== undefined) {
    item = { type: "custom_tool_call", id: `ctc_${n}`, call_id: `call_${n}`, name: respuesta.nombre, input: respuesta.entrada, status: "completed" };
    eventos.push(["response.output_item.added", { output_index: 0, item: { ...item, input: "", status: "in_progress" } }]);
  } else {
    const args = JSON.stringify(respuesta.args);
    item = { type: "function_call", id: `fc_${n}`, call_id: `call_${n}`, name: respuesta.nombre, arguments: args, status: "completed" };
    eventos.push(["response.output_item.added", { output_index: 0, item: { ...item, arguments: "", status: "in_progress" } }],
      ["response.function_call_arguments.delta", { output_index: 0, item_id: item.id, delta: args }],
      ["response.function_call_arguments.done", { output_index: 0, item_id: item.id, arguments: args }]);
  }
  eventos.push(["response.output_item.done", { output_index: 0, item }],
    ["response.completed", { response: { id: `r${n}`, status: "completed", output: [item], usage: uso } }]);
  return eventos;
}

export class Modelo {
  constructor() {
    this.guiones = new Map();
    this.conversaciones = new Map();
    this.pedidos = 0;
    this.raros = [];
  }

  async abrir() {
    this.servidor = http.createServer((pedido, respuesta) => this.atender(pedido, respuesta));
    await new Promise((listo) => this.servidor.listen(0, "127.0.0.1", listo));
    this.url = `http://127.0.0.1:${this.servidor.address().port}`;
  }

  cerrar() {
    this.servidor.closeAllConnections();
    this.servidor.close();
  }

  elegir(cuerpo, entradas) {
    let nombre = null, donde = -1;
    entradas.forEach((entrada, indice) => {
      const marcas = entrada.rol === "usuario" && !entrada.texto.startsWith("[Harness note") ? [...entrada.texto.matchAll(MARCA)] : [];
      if (marcas.length) [nombre, donde] = [marcas.at(-1)[1], indice];
    });
    const tiene = herramientas(cuerpo);
    if (nombre === null || tiene.size === 0) return { texto: "sin guion" };
    this.conversaciones.set(nombre, { entradas, donde });
    const paso = entradas.slice(donde + 1).filter((e) => e.rol === "agente").length;
    let elegido = this.guiones.get(nombre)?.[paso] ?? { texto: "fin" };
    if (typeof elegido === "function") elegido = elegido(entradas);
    if (elegido.texto !== undefined) return elegido;
    const hecha = llamada(elegido, tiene);
    if (hecha !== null) return hecha;
    this.raros.push(`${nombre}: ninguna herramienta sirve para ${JSON.stringify(elegido).slice(0, 200)}; hay ${[...tiene.keys()].join(", ")}`);
    return { texto: "sin herramienta" };
  }

  atender(pedido, respuesta) {
    const partes = [];
    pedido.on("data", (parte) => partes.push(parte));
    pedido.on("end", () => {
      const ruta = pedido.url.split("?")[0];
      const json = (codigo, datos) => {
        respuesta.writeHead(codigo, { "content-type": "application/json" });
        respuesta.end(JSON.stringify(datos));
      };
      if (pedido.method !== "POST") return json(200, { object: "list", data: [], models: [] });
      if (ruta.endsWith("/count_tokens")) return json(200, { input_tokens: 100 });
      const anthropic = ruta.endsWith("/messages");
      if (!anthropic && !ruta.endsWith("/responses")) return json(404, { type: "error", error: { type: "not_found_error", message: "servidor falso" } });
      let eventos;
      try {
        const cuerpo = JSON.parse(Buffer.concat(partes).toString("utf8"));
        const n = ++this.pedidos;
        const elegida = this.elegir(cuerpo, anthropic ? deAnthropic(cuerpo) : deResponses(cuerpo));
        eventos = anthropic ? eventosDeAnthropic(n, cuerpo.model, elegida) : eventosDeResponses(n, elegida);
      } catch (error) {
        this.raros.push(`el modelo falso no entendió un pedido: ${error.stack}`);
        return json(400, { type: "error", error: { type: "invalid_request_error", message: String(error) } });
      }
      respuesta.writeHead(200, { "content-type": "text/event-stream", connection: "close" });
      for (const [tipo, datos] of eventos) respuesta.write(`event: ${tipo}\ndata: ${JSON.stringify({ type: tipo, ...datos })}\n\n`);
      respuesta.end();
    });
  }
}
