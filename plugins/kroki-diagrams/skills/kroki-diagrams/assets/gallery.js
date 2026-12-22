const state = { query: "", engine: "", view: kd.read("kd-view", ["grid", "list"]) };
const cards = document.getElementById("cards");
const empty = document.getElementById("empty");
const search = document.getElementById("search");
const chips = new Map();

function matches(item) {
  const text = [item.title, item.summary, item.engine, item.source].join(" ").toLowerCase();
  return (!state.engine || item.engine === state.engine) && text.includes(state.query);
}

function button(label, onClick, props) {
  const node = kd.el("button", { textContent: label, ...props });
  node.addEventListener("click", onClick);
  return node;
}

function card(item) {
  const link = (label, href) => kd.el("a", { className: "button", href, textContent: label });
  const tags = [kd.el("span", { className: "tag", textContent: item.engine })];
  const actions = [link("SVG", item.svg)];
  if (item.viewer) {
    tags.push(kd.el("span", { className: "tag interactive", textContent: "interactive" }));
    actions.unshift(link("▶ Open viewer", item.viewer));
  }
  if (item.source) {
    actions.push(link("Source", item.source));
  }
  if (item.link) {
    actions.push(button("Copy link", () => kd.copy(item.link), { title: "Copy the shareable Kroki link" }));
  }
  const image = kd.el("img", { className: "diagram", src: item.svg, alt: item.title, loading: "lazy" });
  return kd.el("article", { className: "card" }, [
    kd.el("a", { className: "preview paper", href: item.viewer || item.svg, title: item.title }, [image]),
    kd.el("div", { className: "body" }, [
      kd.el("h2", { textContent: item.title }),
      kd.el("div", { className: "tags" }, tags),
      kd.el("p", { textContent: item.summary || "No summary." }),
      kd.el("div", { className: "actions" }, actions),
    ]),
  ]);
}

function reset() {
  search.value = "";
  Object.assign(state, { query: "", engine: "" });
  draw();
  search.focus();
}

function showEmpty(total) {
  const none = [
    kd.el("h2", { textContent: "No diagrams yet" }),
    kd.el("p", { textContent: "Render a diagram into a folder next to this page and it appears here:" }),
    kd.el("code", { textContent: "python3 scripts/render.py <this-folder>/<name>/<name>.puml --summary \"...\"" }),
    kd.el("p", { className: "muted", textContent: "Each diagram lives in its own folder with its source, SVG and PNG." }),
  ];
  const filtered = [kd.el("h2", { textContent: "No diagram matches" }), button("Clear search and filter", reset)];
  empty.replaceChildren(...(total ? filtered : none));
}

function addFilters() {
  const counts = new Map([["", kd.data.diagrams.length]]);
  kd.data.diagrams.forEach((item) => counts.set(item.engine, (counts.get(item.engine) || 0) + 1));
  [...counts].sort().forEach(([engine, count]) => {
    const chip = button("", () => {
      state.engine = engine;
      draw();
    });
    chip.append(engine || "All", kd.el("b", { textContent: count }));
    chips.set(engine, chip);
  });
  document.getElementById("filters").replaceChildren(...chips.values());
}

function draw() {
  const shown = kd.data.diagrams.filter(matches);
  const total = kd.data.diagrams.length;
  chips.forEach((chip, engine) => {
    chip.ariaPressed = String(state.engine === engine);
  });
  cards.className = state.view;
  cards.replaceChildren(...shown.map(card));
  empty.hidden = shown.length > 0;
  showEmpty(total);
  document.getElementById("count").textContent = `${shown.length} of ${total} diagrams`;
  ["grid", "list"].forEach((view) => {
    document.getElementById(`view-${view}`).ariaPressed = String(state.view === view);
  });
}

["grid", "list"].forEach((view) => {
  document.getElementById(`view-${view}`).addEventListener("click", () => {
    state.view = view;
    kd.write("kd-view", view);
    draw();
  });
});
const find = () => {
  state.query = search.value.trim().toLowerCase();
  draw();
};
search.addEventListener("input", find);
window.addEventListener("pageshow", (event) => event.persisted || find());
document.addEventListener("keydown", (event) => {
  if (event.key === "/" && document.activeElement !== search) {
    event.preventDefault();
    search.focus();
  }
});
addFilters();
draw();
