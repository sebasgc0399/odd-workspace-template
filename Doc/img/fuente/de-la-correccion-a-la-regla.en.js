// The English texts. The message is quoted as odd-ws writes it, in Spanish.
window.TEXTOS = {
  cuadros: [
    { titulo: "The agent writes fetch",
      codigo: ["const respuesta = await {r:fetch(…)}"],
      nota: "Your project uses cliente.pedir() for that." },
    { titulo: "You correct it",
      chat: ["No, use {a:cliente.pedir()}."] },
    { titulo: "You save it as a rule",
      chat: ["/odd-ws:graduar"],
      regla: "TS-01",
      nota: "You see the rule first and say yes. It stays in your rules folder, apart from your code." },
    { titulo: "From then on, it reads it first",
      nota: "If it still writes fetch, a check flags the edit and the agent fixes it.",
      mensaje: ["odd-ws: 1 problema en",
                "src/servicios/bodegas.ts. […]",
                "- línea 11, […]: llama a la",
                "API con cliente.pedir(), no con",
                "fetch {a:(TS-01)}"],
      traduccion: "In English: call the API with cliente.pedir(), not with fetch." },
  ],
  pie: "If no program can check the rule, there is no check: the agent only reads it.",
};
