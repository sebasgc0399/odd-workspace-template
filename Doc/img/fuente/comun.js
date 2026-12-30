// Lo que comparten las ilustraciones: carga los textos del idioma (?lang=es) y avisa el alto a render.mjs.
const LANG = new URLSearchParams(location.search).get("lang") ?? "es";
const NOMBRE = document.documentElement.dataset.nombre;
document.documentElement.lang = LANG;

const el = (etiqueta, clase, ...hijos) => {
  const nodo = document.createElement(etiqueta);
  if (clase) nodo.className = clase;
  nodo.append(...hijos);
  return nodo;
};

// "usa {a:cliente.pedir()}." → texto con un <span class="marca a">.
const conMarcas = (texto) => texto.split(/(\{[ra]:.+?\})/).map((trozo) => {
  const m = trozo.match(/^\{([ra]):(.+)\}$/);
  return m ? el("span", `marca ${m[1]}`, m[2]) : trozo;
});

const lineas = (clase, textos, prefijo = "") =>
  el("div", `impreso ${clase}`, ...textos.map((t) => el("p", "", prefijo && el("span", "indicador", prefijo), ...conMarcas(t))));

async function empezar(dibujar) {
  await new Promise((listo, falla) => {
    const guion = document.createElement("script");
    guion.src = `${NOMBRE}.${LANG}.js`;
    guion.onload = listo;
    guion.onerror = falla;
    document.head.append(guion);
  });
  dibujar(window.TEXTOS);
  await document.fonts.ready;
  window.despuesDeLasFuentes?.();
  document.documentElement.dataset.alto = Math.ceil(document.body.getBoundingClientRect().height);
}

// Un pulso fijo: el mismo dibujo sale igual en cada render. Ondas lentas, no ruido punto a punto.
let trazos = 0;
const pulso = () => { const f = ++trazos * 2.399; return (t) => Math.sin(t * 2 + f) * 0.6 + Math.sin(t * 3 + f * 1.7) * 0.4; };

const curva = (puntos) => {
  let d = `M ${puntos[0].join(" ")}`;
  for (let i = 0; i < puntos.length - 1; i++) {
    const [a, b, c, e] = [puntos[i - 1] ?? puntos[i], puntos[i], puntos[i + 1], puntos[i + 2] ?? puntos[i + 1]];
    d += ` C ${b[0] + (c[0] - a[0]) / 6} ${b[1] + (c[1] - a[1]) / 6}, ${c[0] - (e[0] - b[0]) / 6} ${c[1] - (e[1] - b[1]) / 6}, ${c[0]} ${c[1]}`;
  }
  return d;
};
const ovalo = (cx, cy, rx, ry, temblor = 1.6) => {
  const onda = pulso();
  return curva(Array.from({ length: 27 }, (_, i) => {
    const t = -2.1 + (i / 26) * Math.PI * 2.1;
    const abre = 1 - 0.03 + (i / 26) * 0.06;
    return [cx + Math.cos(t) * (rx * abre + onda(t) * temblor), cy + Math.sin(t) * (ry * abre + onda(t) * temblor)];
  }));
};
const raya = (x1, y1, x2, y2, temblor = 1.4) => {
  const onda = pulso();
  return curva(Array.from({ length: 7 }, (_, i) => [x1 + ((x2 - x1) * i) / 6, y1 + ((y2 - y1) * i) / 6 + onda(i * 0.7) * temblor]));
};

// Una capa de trazos sobre toda la página. trazo("t-azul", raya(…)).
const capaDeTrazos = () => {
  const crear = (nombre) => document.createElementNS("http://www.w3.org/2000/svg", nombre);
  const svg = crear("svg");
  document.body.append(svg);
  return (clase, d) => {
    const p = crear("path");
    p.setAttribute("class", clase);
    p.setAttribute("d", d);
    svg.append(p);
  };
};
const caja = (selector) => document.querySelector(selector).getBoundingClientRect();
