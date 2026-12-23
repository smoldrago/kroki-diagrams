import base64
import json
import re
import xml.etree.ElementTree as ET
from collections import Counter
from itertools import combinations, groupby

TALL_KINDS = {"sequence"}
WIDE_KINDS = {"gantt", "timeline", "timing", "chronology", "journey", "gitgraph"}
ENGINE_KINDS = {"seqdiag": "sequence", "erd": "er"}
UNITS = {None: 1, "px": 1, "pt": 4 / 3, "pc": 16, "mm": 96 / 25.4, "cm": 96 / 2.54, "in": 96}
HEAD_REACH = 15
UNDIRECTED_LINKS = {"composition", "aggregation"}
MAX_WIDTH, MAX_HEIGHT, MAX_RATIO, RATIO_FLOOR = 1600, 2000, 3, 1000
MAX_NODES, MAX_EDGES_PER_NODE, MAX_DENSITY, DENSITY_FLOOR, SHOWN_HUBS = 25, 7, 1.5, 15, 3
MAX_PARTICIPANTS, MAX_MESSAGES = 8, 30
MAX_CROSSINGS, CURVE_STEPS = 9, 12
CURVE = re.compile(r"M[^A-Za-z]+(?:C[^A-Za-z]+)+")
NODE_LIMITS = {"er": 12}
BOLD, LINE_SPACING = {"bold", "700"}, 1.3
NOTE = re.compile(r"GMN\d+")


def local(element):
    return element.tag.rpartition("}")[2]


def parse(data):
    try:
        root = ET.fromstring(data)
    except ET.ParseError:
        return None
    return root if local(root) == "svg" else None


def pixels(value):
    match = re.fullmatch(r"\s*(\d+(?:\.\d+)?)\s*(px|pt|pc|mm|cm|in)?\s*", value or "")
    return float(match.group(1)) * UNITS[match.group(2)] if match else 0


def measure(root, engine):
    box = re.split(r"[\s,]+", root.get("viewBox", "").strip())
    fallback = [pixels(part) for part in box[2:4]] if len(box) == 4 else [0, 0]
    kind = root.get("data-diagram-type") or root.get("aria-roledescription") or ENGINE_KINDS.get(engine, "diagram")
    width, height = (pixels(root.get(side)) or fallback[index] for index, side in enumerate(("width", "height")))
    return round(width), round(height), kind.lower()


def layout_problems(width, height, kind):
    problems = []
    if width > MAX_WIDTH and kind not in WIDE_KINDS:
        problems.append(f"{width} px wide, more than a normal screen ({MAX_WIDTH} px): switch the dominant "
                        "direction to top-to-bottom, shorten labels, or split the diagram")
    if height > MAX_HEIGHT and kind not in TALL_KINDS:
        problems.append(f"{height} px tall (limit {MAX_HEIGHT} px): split the diagram, group its content, "
                        "or switch the dominant direction to left-to-right")
    ratio = max(width, height) / max(1, min(width, height))
    if ratio > MAX_RATIO and max(width, height) > RATIO_FLOOR and kind not in TALL_KINDS | WIDE_KINDS:
        problems.append(f"extreme aspect ratio {ratio:.1f}:1 ({width}x{height} px): rotate the layout "
                        "direction or wrap the chain into grouped rows")
    return problems


def graph_problems(root, graph, kind):
    nodes, edges = graph["nodes"], graph["edges"]
    if kind in WIDE_KINDS or not nodes:
        return []
    if kind in TALL_KINDS:
        return sequence_problems(len(nodes), len(edges))
    problems = size_problems(len(nodes), len(edges), NODE_LIMITS.get(kind, MAX_NODES)) + hub_problems(nodes, edges)
    return problems or crossing_problems(crossings(root, edges))


def crossing_problems(count):
    if count <= MAX_CROSSINGS:
        return []
    return [f"{count} edge crossings (limit {MAX_CROSSINGS}): regroup so that connected nodes share a group, remove a "
            "group that cuts across the flow, or split the diagram"]


def crossings(root, edges):
    groups = {element.get("id"): element for element in root.iter() if element.get("id")}
    curves = [({edge["from"], edge["to"]}, curve(groups[edge["el"]])) for edge in edges]
    return sum(not ends & others and cross(line, other) for (ends, line), (others, other) in combinations(curves, 2))


def curve(group):
    drawn = next((element.get("d", "") for element in group.iter() if local(element) == "path"), "")
    values = numbers(drawn) if CURVE.fullmatch(drawn) else []
    points = list(zip(values[::2], values[1::2]))
    return points[:1] + [bezier(points[start:start + 4], step / CURVE_STEPS)
                         for start in range(0, len(points) - 3, 3) for step in range(1, CURVE_STEPS + 1)]


def bezier(points, t):
    weights = ((1 - t) ** 3, 3 * t * (1 - t) ** 2, 3 * t ** 2 * (1 - t), t ** 3)
    return tuple(round(sum(weight * point[axis] for weight, point in zip(weights, points)), 3) for axis in (0, 1))


def cross(line, other):
    return any((side(a, b, c) > 0) != (side(a, b, d) > 0) and (side(c, d, a) > 0) != (side(c, d, b) > 0)
               for a, b in zip(line, line[1:]) for c, d in zip(other, other[1:]))


def side(a, b, point):
    return (b[0] - a[0]) * (point[1] - a[1]) - (b[1] - a[1]) * (point[0] - a[0])


def sequence_problems(participants, messages):
    problems = []
    if participants > MAX_PARTICIPANTS:
        problems.append(f"{participants} participants (limit {MAX_PARTICIPANTS}): merge or drop helper "
                        "participants, or split the diagram by scenario")
    if messages > MAX_MESSAGES:
        problems.append(f"{messages} messages (limit {MAX_MESSAGES}): split by scenario and move errors and "
                        "retries into a second diagram")
    return problems


def size_problems(nodes, edges, limit):
    problems = []
    if nodes > limit:
        problems.append(f"{nodes} nodes (limit {limit}): split into an overview plus one diagram per area, "
                        "or split by concern")
    if edges >= DENSITY_FLOOR and edges > MAX_DENSITY * nodes:
        problems.append(f"{edges} edges between {nodes} nodes ({edges / nodes:.1f} per node, limit {MAX_DENSITY}): "
                        "drop transitive edges, collapse repeated infrastructure, or split by layer")
    return problems


def hub_problems(nodes, edges):
    links = Counter(end for edge in edges for end in {edge["from"], edge["to"]})
    hubs = [(nodes[index]["label"], count) for index, count in links.most_common() if count > MAX_EDGES_PER_NODE]
    problems = [f"'{name}' has {count} edges (limit {MAX_EDGES_PER_NODE}): collapse it into one shared node or a "
                "note if it is infrastructure, or split the diagram so each part shows only its own edges"
                for name, count in hubs[:SHOWN_HUBS]]
    if len(hubs) > SHOWN_HUBS:
        problems.append(f"{len(hubs) - SHOWN_HUBS} more nodes have more than {MAX_EDGES_PER_NODE} edges")
    return problems


def classes(element):
    return set(element.get("class", "").split())


def numbers(text):
    return [float(number) for number in re.findall(r"-?\d+(?:\.\d+)?", text or "")]


def label(element, fallback):
    texts = [node for node in element.iter() if local(node) == "text" and not words(node).startswith("«")]
    chosen = [node for node in element.iter() if "nodeLabel" in classes(node)][:1]
    chosen = chosen or name_lines(texts)
    chosen = chosen or [node for node in element if local(node) != "title"]
    return " ".join(" ".join(text for node in chosen for text in node.itertext()).split()) or fallback


def name_lines(texts):
    lines = [list(line) for _, line in groupby(texts, key=lambda node: node.get("y"))]
    name = lines[0] if lines else []
    for line in lines[1:]:
        if not continues(name[-1], line[0]):
            break
        name += line
    return name


def continues(last, following):
    gap = sum(numbers(following.get("y"))) - sum(numbers(last.get("y")))
    size = last.get("font-size")
    near = size == following.get("font-size") and 0 < gap <= LINE_SPACING * sum(numbers(size))
    bold = {last.get("font-weight"), following.get("font-weight")} <= BOLD
    return near and (bold or words(last).endswith(","))


def words(element):
    return "".join(element.itertext()).strip()


class Graph:
    def __init__(self, containers):
        self.nodes = {}
        self.edges = []
        self.containers = containers

    def node(self, key, element, fallback):
        if key and element.get("id"):
            entry = self.nodes.setdefault(key, {"label": label(element, fallback), "els": []})
            entry["els"].append(element.get("id"))

    def junction(self, key):
        if key and key not in self.nodes and key not in self.containers:
            self.nodes[key] = {"label": f"junction {sum(not node['els'] for node in self.nodes.values()) + 1}",
                               "els": []}

    def edge(self, element, source, target, directed):
        for end in (source, target):
            if end not in self.nodes and end in self.containers:
                self.node(end, self.containers[end], end)
        if element.get("id") and source in self.nodes and target in self.nodes:
            keys = list(self.nodes)
            self.edges.append({"el": element.get("id"), "from": keys.index(source), "to": keys.index(target),
                               "directed": directed})

    def result(self):
        level = "full" if self.nodes and self.edges else "partial" if self.nodes else "basic"
        return {"level": level, "nodes": list(self.nodes.values()), "edges": self.edges}


def arrow_side(group):
    lines = [numbers(element.get("d")) for element in group.iter() if local(element) == "path"]
    if not lines or len(lines[0]) < 4:
        return 0
    sides = set()
    for element in group.iter():
        spot = numbers(element.get("points"))[:2] or numbers(f"{element.get('cx')} {element.get('cy')}")
        if local(element) in ("polygon", "ellipse") and len(spot) == 2:
            gaps = [abs(spot[0] - x) + abs(spot[1] - y) for x, y in (lines[0][:2], lines[0][-2:])]
            sides.update(side for side in (0, 1) if gaps[side] <= HEAD_REACH and gaps[side] == min(gaps))
    return {(1,): 1, (0,): -1}.get(tuple(sides), 0)


def plantuml_direction(group):
    if "message" in classes(group):
        return 0 if sum(local(element) == "polygon" for element in group.iter()) > 1 else 1
    return 0 if group.get("data-link-type") in UNDIRECTED_LINKS else arrow_side(group)


def plantuml(root):
    groups = [element for element in root.iter() if local(element) == "g"]
    graph = Graph({group.get("id"): group for group in groups if "cluster" in classes(group)})
    notes = set()
    for group in groups:
        if classes(group) & {"entity", "participant", "start_entity", "end_entity"}:
            name = group.get("data-qualified-name", "").strip(".")
            if NOTE.fullmatch(name):
                notes.add(group.get("id"))
            else:
                graph.node(group.get("data-entity-uid") or group.get("id"), group, name)
    for group in groups:
        ends = [group.get("data-entity-1"), group.get("data-entity-2")]
        if classes(group) & {"link", "message"} and not notes & set(ends):
            plantuml_edge(graph, group, ends)
    return graph


def plantuml_edge(graph, group, ends):
    if "link" in classes(group):
        for end in ends:
            graph.junction(end)
    direction = plantuml_direction(group)
    graph.edge(group, *ends[::direction or 1], direction != 0)


def graphviz(root):
    graph = Graph({})
    titled = [(element, element.findtext("{*}title") or "") for element in root.iter() if local(element) == "g"]
    for group, title in titled:
        if "node" in classes(group):
            graph.node(title, group, title)
    for group, title in titled:
        for arrow in re.finditer(r"->|--", title if "edge" in classes(group) else ""):
            ends = [end if end in graph.nodes else end.partition(":")[0]
                    for end in (title[:arrow.start()], title[arrow.end():])]
            if all(end in graph.nodes for end in ends):
                direction = arrow_side(group)
                graph.edge(group, *ends[::direction or 1], direction != 0)
                break
    return graph


def position(element):
    return (numbers(element.get("transform")) + [0, 0])[:2]


def mermaid_ends(path, names, places):
    body = re.sub(r"^(L|id)_|_\d+$", "", path.get("data-id", ""))
    cuts = [(names.get(body[:cut.start()]), names.get(body[cut.end():])) for cut in re.finditer("_", body)]
    found = [ends for ends in cuts if all(ends)]
    if len(found) == 1:
        return found[0]
    try:
        points = json.loads(base64.b64decode(path.get("data-points", "")))
        tips = [(points[0]["x"], points[0]["y"]), (points[-1]["x"], points[-1]["y"])]
    except (ValueError, LookupError, TypeError):
        return found[0] if found else None
    found = found or [tuple(min(places, key=lambda key: distance(tip, places[key]), default=None) for tip in tips)]
    return min(found, key=lambda ends: sum(distance(tip, places[end]) for tip, end in zip(tips, ends) if end))


def distance(a, b):
    return abs(a[0] - b[0]) + abs(a[1] - b[1])


def mermaid(root):
    prefix = root.get("id", "") + "-"
    groups = {group.get("id", "").removeprefix(prefix): group for group in root.iter() if local(group) == "g"}
    graph = Graph({key: group for key, group in groups.items() if "cluster" in classes(group)})
    names = {key: key for key in graph.containers}
    for key, group in groups.items():
        if "node" in classes(group) and key:
            short = re.sub(r"^[A-Za-z]+-(.+)-\d+$", r"\1", key)
            graph.node(key, group, short.replace("root_", ""))
            names[key] = names[short] = key
    places = {key: position(groups[key]) for key in {**graph.nodes, **graph.containers}}
    for path in root.iter():
        drawn = path.get("data-edge") and "edge-thickness-invisible" not in classes(path)
        ends = mermaid_ends(path, names, places) if drawn else None
        if ends:
            graph.edge(path, *ends, bool(path.get("marker-end")) and not path.get("marker-start"))
    return graph


EXTRACTORS = {"plantuml": plantuml, "c4plantuml": plantuml, "mermaid": mermaid}


def analyze(root, engine):
    return EXTRACTORS.get(engine, graphviz)(root).result()
