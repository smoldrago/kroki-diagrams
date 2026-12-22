import re

import page


def build(svg, meta, graph):
    data = {key: meta[key] for key in ("title", "engine", "link", "width", "height")}
    markup = re.sub(r"<\?.*?\?>|<!DOCTYPE.*?>|<!--.*?-->", "", svg.decode("utf-8"), flags=re.DOTALL).strip()
    return page.build("viewer", meta["title"], {**data, **graph}, svg=markup)
