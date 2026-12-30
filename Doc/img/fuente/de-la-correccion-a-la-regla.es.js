// Textos en español. {r:…} es la marca del error; {a:…}, la de la corrección.
window.TEXTOS = {
  cuadros: [
    { titulo: "El agente escribe fetch",
      codigo: ["const respuesta = await {r:fetch(…)}"],
      nota: "En tu proyecto eso va por cliente.pedir()." },
    { titulo: "Lo corriges",
      chat: ["No, usa {a:cliente.pedir()}."] },
    { titulo: "Lo guardas como regla",
      chat: ["/odd-ws:graduar"],
      regla: "TS-01",
      nota: "Ves la regla antes y dices que sí. Queda en tu carpeta de reglas, aparte de tu código." },
    { titulo: "Desde ahí, la lee antes de escribir",
      nota: "Si aun así escribe fetch, un chequeo marca la edición y el agente la corrige.",
      // Recorte literal del mensaje de odd-ws. Los […] marcan lo que falta.
      mensaje: ["odd-ws: 1 problema en",
                "src/servicios/bodegas.ts. […]",
                "- línea 11, […]: llama a la",
                "API con cliente.pedir(), no con",
                "fetch {a:(TS-01)}"] },
  ],
  pie: "Si ningún programa puede comprobar la regla, no hay chequeo: el agente solo la lee.",
};
