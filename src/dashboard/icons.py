"""Local Lucide SVGs, validated before embedding; no remote scripts or CDN."""

from functools import lru_cache
from pathlib import Path
import base64
import xml.etree.ElementTree as ET

DIRECTORY = Path(__file__).with_name("icons")
NAMES = frozenset(
    {
        "layout-dashboard",
        "users-round",
        "shopping-basket",
        "chart-no-axes-combined",
        "book-open-check",
        "refresh-cw",
        "sliders-horizontal",
        "info",
        "triangle-alert",
        "chart-column-increasing",
        "circle-check",
        "arrow-right",
    }
)


@lru_cache(maxsize=len(NAMES))
def svg(name):
    if name not in NAMES:
        raise ValueError("Unknown local icon")
    root = ET.fromstring((DIRECTORY / f"{name}.svg").read_text(encoding="utf-8"))
    allowed_tags = {"svg", "path", "rect", "circle", "ellipse", "line", "polyline", "polygon"}
    allowed_attributes = {
        "width",
        "height",
        "viewBox",
        "fill",
        "stroke",
        "stroke-width",
        "stroke-linecap",
        "stroke-linejoin",
        "d",
        "x",
        "y",
        "x1",
        "x2",
        "y1",
        "y2",
        "cx",
        "cy",
        "r",
        "rx",
        "ry",
        "points",
    }
    for node in root.iter():
        if node.tag.split("}")[-1] not in allowed_tags:
            raise ValueError("Unsafe SVG element")
        if not set(node.attrib) <= allowed_attributes:
            raise ValueError("Unsafe SVG attribute")
        if any("url(" in value.lower() for value in node.attrib.values()):
            raise ValueError("External SVG reference")
    if root.tag.split("}")[-1] != "svg":
        raise ValueError("Expected SVG root")
    # Strip namespaces for a compact, self-contained HTML fragment.
    for node in root.iter():
        node.tag = node.tag.split("}")[-1]
    root.set("xmlns", "http://www.w3.org/2000/svg")
    root.set("stroke-width", "1.9")
    root.set("aria-hidden", "true")
    root.set("focusable", "false")
    return ET.tostring(root, encoding="unicode")


def data_uri(name):
    return "data:image/svg+xml;base64," + base64.b64encode(svg(name).encode()).decode()
