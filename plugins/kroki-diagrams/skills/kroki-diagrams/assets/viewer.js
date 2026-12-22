const $ = (id) => document.getElementById(id);
const stage = $("kd-stage");
const canvas = $("kd-canvas");
const svg = canvas.querySelector("svg");
const view = { x: 0, y: 0, k: 1 };
const size = { w: kd.data.width || 800, h: kd.data.height || 600 };
const mapFit = Math.min(180 / size.w, 130 / size.h);
const mapSize = { w: Math.max(24, Math.round(size.w * mapFit)), h: Math.max(24, Math.round(size.h * mapFit)) };
const mapScale = { x: mapSize.w / size.w, y: mapSize.h / size.h };
const byId = new Map([...svg.querySelectorAll("[id]")].reverse().map((el) => [el.id, el]));
const find = (id) => byId.get(id);
const nodes = kd.data.nodes.map((node) => ({ ...node, els: node.els.map(find).filter(Boolean) }));
const edges = kd.data.edges.map((edge) => ({ ...edge, el: find(edge.el) })).filter((edge) => edge.el);
const marks = ["kd-dim", "kd-sel", "kd-on", "kd-out", "kd-in", "kd-link", "kd-flow", "kd-rev"];
let selected = -1;

function apply() {
  canvas.style.transform = `translate(${view.x}px, ${view.y}px) scale(${view.k})`;
  $("kd-zoom").textContent = `${Math.round(view.k * 100)}%`;
  const box = stage.getBoundingClientRect();
  const frame = $("kd-window").style;
  const left = Math.max(0, -view.x / view.k);
  const top = Math.max(0, -view.y / view.k);
  frame.left = `${left * mapScale.x}px`;
  frame.top = `${top * mapScale.y}px`;
  frame.width = `${Math.max(4, (Math.min(size.w, (box.width - view.x) / view.k) - left) * mapScale.x)}px`;
  frame.height = `${Math.max(4, (Math.min(size.h, (box.height - view.y) / view.k) - top) * mapScale.y)}px`;
}

function fitScale() {
  return Math.min((stage.clientWidth - 48) / size.w, (stage.clientHeight - 48) / size.h, 3);
}

function zoomAt(factor, x, y) {
  const k = Math.min(8, Math.max(Math.min(0.05, fitScale()), view.k * factor));
  view.x = x - (x - view.x) * (k / view.k);
  view.y = y - (y - view.y) * (k / view.k);
  view.k = k;
  apply();
}

function zoomCenter(factor) {
  zoomAt(factor, stage.clientWidth / 2, stage.clientHeight / 2);
}

function centerOn(x, y, k) {
  view.k = k;
  view.x = stage.clientWidth / 2 - x * k;
  view.y = stage.clientHeight / 2 - y * k;
  apply();
}

function fit() {
  centerOn(size.w / 2, size.h / 2, Math.max(0.001, fitScale()));
}

function pan(dx, dy) {
  view.x += dx;
  view.y += dy;
  apply();
}

function middle(element) {
  const box = element.getBoundingClientRect();
  return { x: box.left + box.width / 2, y: box.top + box.height / 2 };
}

function mainLine(edge) {
  const lines = edge.el.matches("path, line") ? [edge.el] : [...edge.el.querySelectorAll("path, line")];
  const drawn = lines.filter((line) => line.getTotalLength);
  return drawn.sort((a, b) => b.getTotalLength() - a.getTotalLength())[0];
}

function startsAtTarget(edge, line) {
  if (!nodes[edge.from].els[0] || !nodes[edge.to].els[0]) {
    return false;
  }
  const ends = [0, line.getTotalLength()].map((at) => line.getPointAtLength(at).matrixTransform(line.getScreenCTM()));
  const gap = (end, index) => {
    const point = middle(nodes[index].els[0]);
    return Math.hypot(point.x - end.x, point.y - end.y);
  };
  return gap(ends[0], edge.to) + gap(ends[1], edge.from) < gap(ends[0], edge.from) + gap(ends[1], edge.to);
}

function animate(edge) {
  const line = mainLine(edge);
  if (line) {
    line.classList.add("kd-flow");
    line.classList.toggle("kd-rev", startsAtTarget(edge, line));
  }
}

function edgeMarks(edge, index) {
  if (edge.from !== index && edge.to !== index) {
    return ["kd-dim"];
  }
  if (!edge.directed) {
    return ["kd-on", "kd-link"];
  }
  animate(edge);
  return ["kd-on", edge.from === index ? "kd-out" : "kd-in"];
}

function neighbors(index) {
  const groups = { out: new Set(), in: new Set(), link: new Set() };
  edges.forEach((edge) => {
    if (edge.from !== index && edge.to !== index) {
      return;
    }
    const other = edge.from === index ? edge.to : edge.from;
    groups[edge.directed ? (edge.from === index ? "out" : "in") : "link"].add(other);
  });
  return groups;
}

function detail(index) {
  const box = $("kd-detail");
  if (index < 0) {
    box.replaceChildren(kd.el("p", { className: "muted", textContent: "Click a node to see what it connects to." }));
    return;
  }
  const titles = { out: "→ sends to", in: "← receives from", link: "— linked with" };
  const groups = neighbors(index);
  const parts = [kd.el("h2", { textContent: nodes[index].label })];
  Object.keys(titles).forEach((kind) => {
    if (groups[kind].size) {
      parts.push(kd.el("h3", { className: kind, textContent: `${titles[kind]} (${groups[kind].size})` }));
      groups[kind].forEach((other) => parts.push(nodeButton(other)));
    }
  });
  box.replaceChildren(...parts);
}

function select(index, reveal) {
  selected = index;
  const related = new Set([index]);
  svg.querySelectorAll(marks.map((mark) => `.${mark}`).join(",")).forEach((el) => el.classList.remove(...marks));
  edges.forEach((edge) => {
    if (index >= 0) {
      edge.el.classList.add(...edgeMarks(edge, index));
    }
    if (edge.from === index || edge.to === index) {
      related.add(edge.from).add(edge.to);
    }
  });
  nodes.forEach((node, other) => {
    const mark = other === index ? "kd-sel" : related.has(other) ? "" : "kd-dim";
    node.els.forEach((el) => mark && index >= 0 && el.classList.add(mark));
  });
  if (reveal && index >= 0 && nodes[index].els[0]) {
    bringIntoView(nodes[index].els[0]);
  }
  detail(index);
  list();
}

function bringIntoView(element) {
  const point = middle(element);
  const box = stage.getBoundingClientRect();
  const inside = point.x > box.left && point.x < box.right && point.y > box.top && point.y < box.bottom;
  if (!inside) {
    pan(box.left + box.width / 2 - point.x, box.top + box.height / 2 - point.y);
  }
}

function nodeButton(index) {
  const button = kd.el("button", { textContent: nodes[index].label, ariaPressed: String(index === selected) });
  button.addEventListener("click", () => {
    select(index, true);
    $("kd-nodes").querySelector("[aria-pressed=true]")?.focus();
  });
  return button;
}

function list() {
  const query = $("kd-search").value.trim().toLowerCase();
  const items = nodes
    .map((node, index) => ({ index, label: node.label }))
    .filter((item) => item.label.toLowerCase().includes(query))
    .sort((a, b) => a.label.localeCompare(b.label))
    .map((item) => kd.el("li", {}, [nodeButton(item.index)]));
  const none = kd.el("li", { className: "muted", textContent: nodes.length ? "No node matches." : "No selectable nodes found." });
  $("kd-nodes").replaceChildren(...(items.length ? items : [none]));
}

function drag(target, onMove, onClick) {
  target.addEventListener("pointerdown", (down) => {
    let last = down;
    let moved = 0;
    target.setPointerCapture(down.pointerId);
    target.classList.add("dragging");
    const move = (event) => {
      moved += Math.abs(event.clientX - last.clientX) + Math.abs(event.clientY - last.clientY);
      onMove(event, last);
      last = event;
    };
    const stop = (event) => {
      ["pointermove", "pointerup", "pointercancel"].forEach((name, at) => target.removeEventListener(name, at ? stop : move));
      target.classList.remove("dragging");
      if (moved < 4 && event.type === "pointerup") {
        onClick(event, down);
      }
    };
    target.addEventListener("pointermove", move);
    target.addEventListener("pointerup", stop);
    target.addEventListener("pointercancel", stop);
  });
}

function mapMove(event) {
  const box = $("kd-minimap").getBoundingClientRect();
  centerOn((event.clientX - box.left) / mapScale.x, (event.clientY - box.top) / mapScale.y, view.k);
}

function setup() {
  svg.setAttribute("width", size.w);
  svg.setAttribute("height", size.h);
  svg.style.width = `${size.w}px`;
  svg.style.height = `${size.h}px`;
  svg.style.maxWidth = "none";
  nodes.forEach((node, index) => node.els.forEach((el) => el.setAttribute("data-kd-node", index)));
  const map = $("kd-map");
  map.width = mapSize.w;
  map.height = mapSize.h;
  $("kd-minimap").style.width = `${mapSize.w}px`;
  $("kd-minimap").style.height = `${mapSize.h}px`;
  map.src = `data:image/svg+xml;charset=utf-8,${encodeURIComponent(new XMLSerializer().serializeToString(svg))}`;
  $("kd-engine").textContent = kd.data.engine;
  $("kd-level").textContent = `${kd.data.level} · ${nodes.length} nodes · ${edges.length} edges`;
  $("kd-side").hidden = nodes.length === 0;
}

function fromHash() {
  let wanted = window.location.hash.slice(1);
  try {
    wanted = decodeURIComponent(wanted);
  } catch {
    wanted = "";
  }
  wanted = wanted.toLowerCase();
  select(wanted ? nodes.findIndex((node) => node.label.toLowerCase() === wanted) : -1, true);
}

const keys = {
  "+": () => zoomCenter(1.25),
  "=": () => zoomCenter(1.25),
  "-": () => zoomCenter(0.8),
  0: fit,
  1: () => centerOn(size.w / 2, size.h / 2, 1),
  ArrowLeft: () => pan(60, 0),
  ArrowRight: () => pan(-60, 0),
  ArrowUp: () => pan(0, 60),
  ArrowDown: () => pan(0, -60),
  Escape: () => select(-1),
  "/": () => $("kd-search").focus(),
};

setup();
drag(stage, (event, last) => pan(event.clientX - last.clientX, event.clientY - last.clientY), (event, down) => {
  const hit = down.target.closest("[data-kd-node]");
  select(hit ? Number(hit.getAttribute("data-kd-node")) : -1);
});
drag($("kd-minimap"), mapMove, mapMove);
$("kd-minimap").addEventListener("pointerdown", (event) => event.stopPropagation());
stage.addEventListener("wheel", (event) => {
  event.preventDefault();
  const box = stage.getBoundingClientRect();
  zoomAt(Math.exp(-event.deltaY * 0.0015), event.clientX - box.left, event.clientY - box.top);
}, { passive: false });
document.addEventListener("keydown", (event) => {
  const typing = event.target.matches("input") && event.key !== "Escape";
  if (keys[event.key] && !typing && !event.ctrlKey && !event.metaKey && !event.altKey) {
    event.preventDefault();
    keys[event.key]();
  }
});
$("kd-in").addEventListener("click", () => zoomCenter(1.25));
$("kd-out").addEventListener("click", () => zoomCenter(0.8));
$("kd-fit").addEventListener("click", fit);
$("kd-actual").addEventListener("click", keys[1]);
$("kd-copy").addEventListener("click", () => kd.copy(kd.data.link));
$("kd-search").addEventListener("input", list);
window.addEventListener("pageshow", (event) => event.persisted || list());
window.addEventListener("resize", apply);
window.addEventListener("hashchange", fromHash);
fromHash();
fit();
